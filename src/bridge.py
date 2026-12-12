#!/usr/bin/env python3
"""muse-ego-bridge runner.

File-based bridge: tasks dropped into inbox/*.js are executed sequentially
via `ego-browser nodejs`; structured receipts land in outbox/.

SECURITY: this is NOT a sandbox. A task runs with the full privileges of
the current user (Node fs + child_process + logged-in browser). Whoever
can write inbox/ can execute arbitrary code as this user. The checks here
(permissions, atomic claim, timeouts, caps, redaction, static warnings)
reduce accidents and some abuse; they do not create a trust boundary.
See SECURITY.md.
"""
import argparse
import fcntl
import hashlib
import json
import os
import re
import resource
import shutil
import signal
import stat
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

VERSION = "0.1.0"
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}\.js$")
# Static risk signals. Bypassable by construction; used for warnings and
# for the optional block-dangerous policy, never as a sandbox claim.
RISK_PATTERNS = {
    "child_process": re.compile(r"child_process|execSync|execFile|spawnSync"),
    "filesystem": re.compile(r"node:fs|require\(['\"]fs['\"]\)|from ['\"]fs['\"]"),
    "credential_path": re.compile(r"\.ssh|id_rsa|id_ed25519|\.env\b|keychain|credentials"),
    "env_access": re.compile(r"process\.env"),
    "network_exfil": re.compile(r"fetch\(|https?\.request|net\.connect"),
    "dynamic_eval": re.compile(r"\beval\(|new Function"),
}
REDACT_PATTERNS = [
    (re.compile(r"Bearer\s+[A-Za-z0-9._\-]{8,}"), "Bearer [REDACTED]"),
    (re.compile(r"\bsk-[A-Za-z0-9]{16,}\b"), "[REDACTED]"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{16,}\b"), "[REDACTED]"),
    (re.compile(r"\bAKIA[A-Z0-9]{16}\b"), "[REDACTED]"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"),
     "[REDACTED PRIVATE KEY]"),
]


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def redact(text):
    for pat, repl in REDACT_PATTERNS:
        text = pat.sub(repl, text)
    return text


class Config:
    def __init__(self, home=None):
        self.home = Path(home or os.environ.get("EGO_BRIDGE_HOME", Path.home() / "ego-bridge"))
        self.timeout = float(os.environ.get("EGO_BRIDGE_TIMEOUT", "600"))
        self.max_task_bytes = int(os.environ.get("EGO_BRIDGE_MAX_TASK_BYTES", str(1024 * 1024)))
        self.max_output_bytes = int(os.environ.get("EGO_BRIDGE_MAX_OUTPUT_BYTES", str(1024 * 1024)))
        self.retention_days = float(os.environ.get("EGO_BRIDGE_RETENTION_DAYS", "7"))
        self.max_queue = int(os.environ.get("EGO_BRIDGE_MAX_QUEUE", "100"))
        self.policy = os.environ.get("EGO_BRIDGE_POLICY", "warn")  # warn | block-dangerous
        self.redact_output = os.environ.get("EGO_BRIDGE_REDACT", "1") == "1"
        self.ego_browser = os.environ.get("EGO_BRIDGE_EGO_BROWSER", "")

    @property
    def inbox(self): return self.home / "inbox"
    @property
    def processing(self): return self.home / "processing"
    @property
    def outbox(self): return self.home / "outbox"
    @property
    def done(self): return self.home / "done"
    @property
    def pause_file(self): return self.home / "PAUSED"


def ensure_dirs(cfg):
    for d in (cfg.home, cfg.inbox, cfg.processing, cfg.outbox, cfg.done):
        if d.is_symlink():
            raise SystemExit(f"refusing symlinked bridge directory: {d}")
        d.mkdir(parents=True, exist_ok=True)
        os.chmod(d, 0o700)


def check_dir_safety(cfg):
    problems = []
    for d in (cfg.home, cfg.inbox, cfg.processing, cfg.outbox, cfg.done):
        if not d.exists():
            problems.append(f"missing: {d}")
            continue
        if d.is_symlink():
            problems.append(f"symlink directory: {d}")
            continue
        st = d.stat()
        if st.st_uid != os.getuid():
            problems.append(f"owner mismatch: {d}")
        if stat.S_IMODE(st.st_mode) & 0o077:
            problems.append(f"permissions too wide ({oct(stat.S_IMODE(st.st_mode))}): {d}")
    return problems


def resolve_ego_browser(cfg):
    """Resolve to a checked absolute path; never trust PATH blindly at exec time."""
    candidate = cfg.ego_browser or shutil.which("ego-browser") or ""
    if not candidate:
        # LaunchAgent environments have a minimal PATH; check the documented
        # onboarding location directly.
        fallback = Path.home() / ".local" / "bin" / "ego-browser"
        if fallback.exists():
            candidate = str(fallback)
    if not candidate:
        return None, "ego-browser not found (install ego lite and finish onboarding)"
    p = Path(candidate)
    if not p.is_absolute():
        return None, f"ego-browser path is not absolute: {candidate}"
    if p.is_symlink():
        # Follow once, then validate the real target.
        p = p.resolve()
    if not p.is_file() or not os.access(p, os.X_OK):
        return None, f"ego-browser is not an executable file: {p}"
    st = p.stat()
    if st.st_uid not in (os.getuid(), 0):
        return None, f"ego-browser owned by unexpected uid {st.st_uid}: {p}"
    # macOS app bundles commonly ship group-writable helpers (admin group);
    # reject only world-writable binaries, which any local user could replace.
    if stat.S_IMODE(st.st_mode) & 0o002:
        return None, f"ego-browser is world writable: {p}"
    return str(p), None


def write_private(path, data_bytes):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        os.write(fd, data_bytes)
    finally:
        os.close(fd)


def receipt(cfg, name, **fields):
    rec = {
        "schema": "muse-ego-bridge/receipt@1",
        "version": VERSION,
        "task": name,
        "untrusted_output": True,
        "finished_at": now_iso(),
    }
    rec.update(fields)
    write_private(cfg.outbox / f"{name}.receipt.json",
                  (json.dumps(rec, ensure_ascii=False, indent=2) + "\n").encode())
    return rec


def cleanup(cfg):
    cutoff = time.time() - cfg.retention_days * 86400
    removed = 0
    for d in (cfg.done, cfg.outbox):
        if not d.exists():
            continue
        for f in d.iterdir():
            try:
                if f.is_file() and not f.is_symlink() and f.stat().st_mtime < cutoff:
                    f.unlink()
                    removed += 1
            except OSError:
                pass
    return removed


def _limits():
    # Best-effort resource limits; unsupported limits are ignored.
    for res, val in ((resource.RLIMIT_CPU, 900), (resource.RLIMIT_FSIZE, 64 * 1024 * 1024)):
        try:
            resource.setrlimit(res, (val, val))
        except (ValueError, OSError):
            pass


def run_task(cfg, ego_browser, claimed_path, name):
    started = now_iso()
    t0 = time.monotonic()
    data = claimed_path.read_bytes()
    task_hash = sha256_bytes(data)
    text = data.decode("utf-8", "replace")
    risks = sorted(k for k, pat in RISK_PATTERNS.items() if pat.search(text))
    base = {"task_sha256": task_hash, "started_at": started, "risk_signals": risks,
            "policy": cfg.policy}
    if cfg.policy == "block-dangerous" and risks:
        write_private(cfg.outbox / f"{name}.stdout.txt", b"")
        write_private(cfg.outbox / f"{name}.stderr.txt",
                      f"blocked by policy=block-dangerous: {', '.join(risks)}\n".encode())
        return receipt(cfg, name, status="blocked", exit_code=None, timed_out=False,
                       duration_s=round(time.monotonic() - t0, 3), **base)
    env = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": str(Path.home()),
           "LANG": os.environ.get("LANG", "en_US.UTF-8")}
    proc = subprocess.Popen(
        [ego_browser, "nodejs"], stdin=subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        cwd=str(cfg.home), env=env, start_new_session=True,
        preexec_fn=_limits if os.name == "posix" else None)
    out_chunks, err_chunks = [], []
    truncated = {"out": False, "err": False}

    def drain(stream, chunks, key):
        total = 0
        while True:
            chunk = stream.read(65536)
            if not chunk:
                break
            if total < cfg.max_output_bytes:
                keep = chunk[: cfg.max_output_bytes - total]
                chunks.append(keep)
                total += len(keep)
                if len(keep) < len(chunk):
                    truncated[key] = True
            else:
                truncated[key] = True

    threads = [threading.Thread(target=drain, args=(proc.stdout, out_chunks, "out"), daemon=True),
               threading.Thread(target=drain, args=(proc.stderr, err_chunks, "err"), daemon=True)]
    for t in threads:
        t.start()
    timed_out = False
    try:
        proc.stdin.write(data)
        proc.stdin.close()
    except BrokenPipeError:
        pass
    try:
        proc.wait(timeout=cfg.timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            pass
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            proc.wait()
    for t in threads:
        t.join(timeout=5)
    proc.stdout.close(); proc.stderr.close()
    out = b"".join(out_chunks)
    err = b"".join(err_chunks)
    if cfg.redact_output:
        out = redact(out.decode("utf-8", "replace")).encode()
        err = redact(err.decode("utf-8", "replace")).encode()
    if truncated["out"]:
        out += b"\n[output truncated at cap]\n"
    if truncated["err"]:
        err += b"\n[output truncated at cap]\n"
    write_private(cfg.outbox / f"{name}.stdout.txt", out)
    write_private(cfg.outbox / f"{name}.stderr.txt", err)
    return receipt(
        cfg, name,
        status="timeout" if timed_out else ("ok" if proc.returncode == 0 else "failed"),
        exit_code=proc.returncode, timed_out=timed_out,
        duration_s=round(time.monotonic() - t0, 3),
        stdout_sha256=sha256_bytes(out), stderr_sha256=sha256_bytes(err),
        stdout_truncated=truncated["out"], stderr_truncated=truncated["err"],
        **base)


def process_once(cfg):
    """Claim and run queued tasks sequentially. Returns list of receipts."""
    # Validate pre-existing dirs before ensure_dirs would silently re-chmod them.
    pre = [p for p in check_dir_safety(cfg) if not p.startswith("missing:")]
    if pre:
        raise SystemExit("unsafe bridge directories: " + "; ".join(pre))
    ensure_dirs(cfg)
    problems = check_dir_safety(cfg)
    if problems:
        raise SystemExit("unsafe bridge directories: " + "; ".join(problems))
    if cfg.pause_file.exists():
        return []
    ego_browser, err = resolve_ego_browser(cfg)
    if err:
        raise SystemExit(err)
    results = []
    queued = sorted(p for p in cfg.inbox.iterdir() if p.name.endswith(".js"))
    if len(queued) > cfg.max_queue:
        queued = queued[: cfg.max_queue]
    for task in queued:
        name = task.name[:-3]
        if task.is_symlink() or not NAME_RE.match(task.name) or not task.is_file():
            claimed = cfg.processing / task.name
            try:
                os.rename(task, claimed)
            except OSError:
                continue
            write_private(cfg.outbox / f"{name}.stderr.txt",
                          b"rejected: symlink, invalid name, or non-regular file\n")
            write_private(cfg.outbox / f"{name}.stdout.txt", b"")
            results.append(receipt(cfg, name, status="rejected", exit_code=None,
                                   timed_out=False, started_at=now_iso()))
            os.rename(claimed, cfg.done / task.name)
            continue
        if task.stat().st_size > cfg.max_task_bytes:
            claimed = cfg.processing / task.name
            os.rename(task, claimed)
            write_private(cfg.outbox / f"{name}.stderr.txt", b"rejected: task too large\n")
            write_private(cfg.outbox / f"{name}.stdout.txt", b"")
            results.append(receipt(cfg, name, status="rejected", exit_code=None,
                                   timed_out=False, started_at=now_iso()))
            os.rename(claimed, cfg.done / task.name)
            continue
        claimed = cfg.processing / task.name
        try:
            os.rename(task, claimed)  # atomic claim; loser of a race gets ENOENT
        except OSError:
            continue
        try:
            results.append(run_task(cfg, ego_browser, claimed, name))
        finally:
            dest = cfg.done / task.name
            if dest.exists():
                dest = cfg.done / f"{name}.{int(time.time())}.js"
            os.rename(claimed, dest)
    cleanup(cfg)
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(prog="muse-ego-bridge")
    ap.add_argument("command", choices=["run-once", "daemon", "doctor", "pause", "resume", "cleanup"])
    ap.add_argument("--home", default=None)
    ap.add_argument("--interval", type=float, default=2.0)
    args = ap.parse_args(argv)
    cfg = Config(args.home)
    if args.command == "doctor":
        ensure_dirs(cfg)
        ego, err = resolve_ego_browser(cfg)
        report = {"version": VERSION, "home": str(cfg.home),
                  "ego_browser": ego, "ego_browser_error": err,
                  "dir_problems": check_dir_safety(cfg),
                  "paused": cfg.pause_file.exists(),
                  "policy": cfg.policy, "timeout_s": cfg.timeout,
                  "queue": len(list(cfg.inbox.glob("*.js"))) if cfg.inbox.exists() else 0}
        print(json.dumps(report, indent=2))
        return 0 if ego and not report["dir_problems"] else 1
    if args.command == "pause":
        ensure_dirs(cfg)
        write_private(cfg.pause_file, b"paused\n")
        print("paused")
        return 0
    if args.command == "resume":
        cfg.pause_file.unlink(missing_ok=True)
        print("resumed")
        return 0
    if args.command == "cleanup":
        ensure_dirs(cfg)
        print(f"removed {cleanup(cfg)} expired files")
        return 0
    # Single-instance lock for run-once and daemon.
    ensure_dirs(cfg)
    lock_fd = os.open(cfg.home / ".lock", os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("another bridge instance is running", file=sys.stderr)
        return 1
    if args.command == "run-once":
        for rec in process_once(cfg):
            print(json.dumps({"task": rec["task"], "status": rec["status"],
                              "exit_code": rec["exit_code"]}))
        return 0
    while True:  # daemon
        try:
            process_once(cfg)
        except SystemExit as e:
            print(f"bridge: {e}", file=sys.stderr)
        time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())
