# v0.1.0 release candidate — verification record

Date: 2026-12-12. Status: verified on a real Mac in an isolated bridge
home with a separate LaunchAgent label; original running bridge untouched;
test instance fully uninstalled and purged afterwards.

## Automated tests (stub ego-browser; no browser/account/network)
11 tests, all passing (`python3 -m unittest discover -s tests`):
smoke + structured receipt + 0700 dirs; failure exit code; timeout kills
process group; output cap + secret redaction; symlink/bad-name rejection;
oversized task rejection; block-dangerous policy; pause + retention
cleanup; wide-permission refusal; doctor CLI.
Plus a manual end-to-end run in a temp bridge home: doctor, pause, resume,
atomic drop, run-once, receipt JSON verified.

## Scans
- Personal identifiers (names, accounts, phone numbers, personal paths):
  none found in the project tree.
- Credential literals: none; the only secret-shaped strings are clearly
  fake redaction-test fixtures.
- Third-party code: none copied. ego lite / ego-browser referenced as an
  external dependency with official install route; upstream repo is MIT,
  the app itself is a separate download and is not bundled.

## Known limitations (must stay in README/SECURITY)
- Not a sandbox: inbox write = arbitrary code execution as the user,
  including logged-in browser sessions. Prompt injection via page output
  and credential leakage via task code remain possible by design; the
  mitigations are accident reduction, not isolation.
- at-least-once crash semantics; side-effecting tasks must be idempotent.
- Real-Mac install test (2026-12-12) caught and fixed two issues:
  app-bundle ego-browser is group-writable (now only world-writable is
  rejected), and LaunchAgent PATH lacks ~/.local/bin (installer now
  embeds absolute paths; runner has a documented-location fallback).
  Final run: smoke task ok, doctor clean, pause/resume/uninstall verified.
- Trademark rules for the "ego" name unverified; disclaimer included.
