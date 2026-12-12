# Changelog

## v0.1.0 (2026-12-12)
- Hardened Python runner replacing the original shell loop: atomic claim
  into processing/, single-instance lock, process-group timeout kill,
  permission/symlink/name/size validation, output caps, secret-pattern
  redaction, retention cleanup, structured JSON receipts.
- Optional block-dangerous static policy (seatbelt, not a sandbox).
- Install/uninstall/pause/resume/doctor scripts; dynamic LaunchAgent
  generation; read-only --check and doctor diagnostics.
- Automated tests with a stub ego-browser (no browser/account/network).
- Bilingual README, SECURITY.md, architecture and origin timeline docs.

## Pre-history (private deployment)
- 2026-11-30: single-task timeout added (120s, later 600s) after hung
  page-load waits blocked the queue.
- 2026-11-17: original bridge built in one session — inbox/outbox/done
  file protocol, 2s polling daemon, LaunchAgent persistence; first tasks
  round-tripped the same evening.
