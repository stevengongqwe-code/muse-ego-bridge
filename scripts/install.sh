#!/bin/bash
# muse-ego-bridge installer. Idempotent. --check is read-only.
# WARNING: this installs a persistent local code-execution channel.
# Read SECURITY.md first. It is not a sandbox.
set -eu
BRIDGE_HOME="${EGO_BRIDGE_HOME:-$HOME/ego-bridge}"
LABEL="${EGO_BRIDGE_LABEL:-local.muse-ego-bridge}"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [ "${1:-}" = "--check" ]; then
  command -v ego-browser || echo "ego-browser: NOT FOUND (install ego lite, finish onboarding)"
  command -v python3 || echo "python3: NOT FOUND"
  [ -d "$BRIDGE_HOME" ] && echo "bridge home: $BRIDGE_HOME" || echo "bridge home: absent"
  [ -f "$PLIST" ] && echo "launchagent: $PLIST" || echo "launchagent: absent"
  exit 0
fi
command -v ego-browser >/dev/null || { echo "ego-browser not found. Install ego lite from the official source and finish onboarding first."; exit 1; }
command -v python3 >/dev/null || { echo "python3 not found."; exit 1; }
mkdir -p "$BRIDGE_HOME/inbox" "$BRIDGE_HOME/processing" "$BRIDGE_HOME/outbox" "$BRIDGE_HOME/done"
chmod 700 "$BRIDGE_HOME" "$BRIDGE_HOME/inbox" "$BRIDGE_HOME/processing" "$BRIDGE_HOME/outbox" "$BRIDGE_HOME/done"
cp "$ROOT/src/bridge.py" "$BRIDGE_HOME/bridge.py"
chmod 700 "$BRIDGE_HOME/bridge.py"
mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<PLIST_EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array><string>$(command -v python3)</string><string>$BRIDGE_HOME/bridge.py</string><string>daemon</string></array>
  <key>EnvironmentVariables</key>
  <dict>
    <key>EGO_BRIDGE_HOME</key><string>$BRIDGE_HOME</string>
    <key>EGO_BRIDGE_EGO_BROWSER</key><string>$(command -v ego-browser)</string>
    <key>PATH</key><string>$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string>
  </dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
</dict>
</plist>
PLIST_EOF
launchctl bootout "gui/$(id -u)" "$PLIST" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
printf "console.log('muse-ego-bridge smoke ok');\n" > "$BRIDGE_HOME/inbox/.tmp-smoke.js"
mv "$BRIDGE_HOME/inbox/.tmp-smoke.js" "$BRIDGE_HOME/inbox/smoke.js"
echo "Installed. Check $BRIDGE_HOME/outbox/smoke.receipt.json"
