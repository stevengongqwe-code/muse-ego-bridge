# muse-ego-bridge

A tiny file-based bridge that lets **Muse** — a remote personal AI agent
that by design has no shell on your Mac — reach the local **ego lite**
browser through the `ego-browser` CLI and read structured results back
as files. Local agents can already drive ego lite; Muse could not.
This bridge is the missing connection.

> **Security warning, read first.** This is **not a sandbox**. A task runs
> with your full user privileges: Node `fs`, `child_process`, and your
> logged-in browser sessions. Whoever can write `~/ego-bridge/inbox/*.js`
> can execute arbitrary code as you. File permissions, static risk scans,
> and redaction in this project reduce accidents; they do not create a
> trust boundary, and no signature scheme bolted onto arbitrary JS would
> change that. Only use it where every writer of the inbox is fully
> trusted, and treat web page content returned in outputs as untrusted
> data that may contain prompt injection. See SECURITY.md.

## How it works

1. The agent atomically drops a task: write `inbox/.tmp-<name>.js`, rename
   to `inbox/<name>.js`.
2. A LaunchAgent runs the daemon, which polls every 2 seconds, atomically
   claims tasks into `processing/`, and executes them sequentially with
   `ego-browser nodejs`.
3. Results land in `outbox/`: `<name>.stdout.txt`, `<name>.stderr.txt`, and
   a structured `<name>.receipt.json` (task hash, times, exit code, timeout
   flag, output hashes, risk signals, `untrusted_output: true`).
4. Single-task timeout (default 600s) kills the whole process group.
   Output is capped and common secret patterns are redacted by default.
   `done/` and `outbox/` expire after a retention period (default 7 days).

Semantics are at-least-once across crashes: side-effecting tasks must be
idempotent.

## Requirements

- macOS, Python 3.9+, and [ego lite](https://github.com/CitroLabs/ego-lite)
  installed with onboarding completed so `ego-browser` is on PATH (usually
  `~/.local/bin`). This project bundles neither the app nor the official
  Skill; install them from the official source.
- A remote agent channel that can write/read files in your home directory.

## Install / operate

```bash
scripts/install.sh --check   # read-only status
scripts/install.sh           # install + LaunchAgent + smoke task
scripts/doctor.sh            # diagnostics (JSON)
scripts/pause.sh             # stop claiming new tasks
scripts/resume.sh
scripts/uninstall.sh         # unload; add --purge to delete bridge data
```

Configuration via environment in the LaunchAgent or shell:
`EGO_BRIDGE_HOME`, `EGO_BRIDGE_TIMEOUT`, `EGO_BRIDGE_MAX_TASK_BYTES`,
`EGO_BRIDGE_MAX_OUTPUT_BYTES`, `EGO_BRIDGE_RETENTION_DAYS`,
`EGO_BRIDGE_MAX_QUEUE`, `EGO_BRIDGE_POLICY=warn|block-dangerous`,
`EGO_BRIDGE_REDACT=0|1`, `EGO_BRIDGE_EGO_BROWSER=/abs/path`.

`block-dangerous` rejects tasks whose source matches static risk patterns
(child_process, credential paths, env access, dynamic eval, network calls).
It is a seatbelt against accidents and naive injection, easily bypassed by
determined code, and must not be described as isolation.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

Tests use a stub `ego-browser`; no browser, account, or network is touched.

## Origin

Built 2026-11-17 after GUI automation proved unable to drive the ego lite
web layer from a remote agent; hardened in 2026-12 (OPERATION NEXUS).
See docs/TIMELINE.md and docs/ARCHITECTURE.md. Bridge code is original;
ego lite / ego-browser are third-party components by CitroLabs used as an
external dependency only. Not affiliated with or endorsed by CitroLabs.

## License

MIT. See LICENSE.
