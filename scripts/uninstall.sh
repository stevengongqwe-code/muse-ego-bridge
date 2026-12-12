#!/bin/bash
# Unload LaunchAgent. Bridge data is kept unless --purge is given.
set -eu
BRIDGE_HOME="${EGO_BRIDGE_HOME:-$HOME/ego-bridge}"
LABEL="${EGO_BRIDGE_LABEL:-local.muse-ego-bridge}"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
launchctl bootout "gui/$(id -u)" "$PLIST" 2>/dev/null || true
rm -f "$PLIST"
if [ "${1:-}" = "--purge" ]; then
  echo "Purging $BRIDGE_HOME (task history and outputs are sensitive logs)."
  rm -rf "$BRIDGE_HOME"
else
  echo "Uninstalled. Data kept at $BRIDGE_HOME; rerun with --purge to delete it."
fi
