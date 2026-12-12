# Security model / 安全说明

## One-sentence threat model
**Whoever can write `~/ego-bridge/inbox/*.js` can execute arbitrary code as
your macOS user.** The bridge is a trusted-local automation channel, not a
sandbox and not an authenticated API.

## Why
- Tasks run via `ego-browser nodejs`; the runtime exposes Node `fs` and
  `child_process` (verified 2026-11-30), on top of the logged-in browser.
- The runner performs no signature, identity, or capability checks.
- The LaunchAgent (RunAtLoad + KeepAlive, per-user gui domain) makes the
  channel persistent across logins.
- `done/` and `outbox/` retain task source and output in plaintext with no
  expiry in the audited version (156 task scripts / 159 outputs at audit
  time). Treat both as sensitive behavior logs; never commit them.

## What the bridge does NOT do
- No network listener, no open ports, no credential storage of its own.
- No privilege escalation: it runs as the logged-in user, never root.

## Implemented in v0.1.0 (accident reduction, not a trust boundary)
- 0700 bridge directories validated at startup; symlinked dirs refused.
- Atomic claim inbox -> processing; single-instance lock; unique-name and size checks; symlink tasks rejected.
- Process-group timeout kill; output caps; retention cleanup; structured receipts with hashes.
- ego-browser resolved to a checked absolute path (owner/executable/writable checks).
- Pause/resume/doctor/uninstall; optional block-dangerous static policy; default secret-pattern redaction.

## Still required / known gaps before calling this safe for broader use
1. README first screen states the threat model above.
2. Installer creates 0700 directories; runner validates owner/permissions
   and rejects symlinks and non-regular files.
3. Atomic delivery (tmp + rename) and atomic claim (processing/ state),
   unique task IDs, no overwrite of prior records.
4. Document at-least-once semantics; side-effecting tasks must be idempotent
   and must not auto-rerun after a crash into an unknown state.
5. Process-group timeout kill; configurable timeout; output size cap;
   retention policy with automatic cleanup.
6. Structured result envelope (task hash, times, exit code, timeout flag)
   separate from stdout/stderr; audit log keeps metadata only.
7. Resolve `ego-browser` by checked absolute path instead of trusting PATH.
8. Pause / status / uninstall commands; install-time checks that fail
   without leaving a half-installed state.

## Optional hardening
Task signing (Ed25519/HMAC) with nonce + expiry, capability tiers enforced
outside task code, allowlist task templates with arbitrary JS as an explicit
unsafe developer mode, dedicated macOS user or VM isolation, egress
allowlist, human approval for publish/message/delete/pay/shell actions.

## Reporting
Until a public repository exists, report issues to the maintainer directly.
Do not include task files or outputs containing personal data in reports.
