#!/usr/bin/env bash
set -euo pipefail

# Prevent running as root
if [ "$(id -u)" -eq 0 ]; then
  echo "Error: Do not run this script as root. Run it as your regular user."
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "This will stop and remove the steam-presence background service and delete:"
echo "  $SCRIPT_DIR/venv"
echo "(Your config.json and data/ folder will be kept.)"
read -r -p "Press Enter to continue or Ctrl+C to cancel..."
echo ""

if [[ "$OSTYPE" == "linux-gnu"* || "$OSTYPE" == "linux" ]]; then
  echo "Stopping and removing systemd user service..."
  SERVICE_FILE="$HOME/.config/systemd/user/steam-presence.service"

  systemctl --user stop steam-presence.service 2>/dev/null || true
  systemctl --user disable steam-presence.service 2>/dev/null || true
  rm -f "$SERVICE_FILE"
  systemctl --user daemon-reload
  systemctl --user reset-failed steam-presence.service 2>/dev/null || true

elif [[ "$OSTYPE" == "darwin"* ]]; then
  echo "Stopping and removing macOS LaunchAgent..."
  PLIST_DIR="$HOME/Library/LaunchAgents"

  # Remove both the fork plist and legacy upstream plist if present
  for label in "com.github.itachi1621.steam-presence.plist" "com.github.justtemmie.steam-presence.plist"; do
    PLIST="$PLIST_DIR/$label"
    if [ -f "$PLIST" ]; then
      launchctl unload "$PLIST" 2>/dev/null || true
      rm -f "$PLIST"
    fi
  done

  # Clean up legacy wrapper script and macOS log files if present
  rm -f "$SCRIPT_DIR/steam-presence"
  rm -f "$SCRIPT_DIR/steam-presence.log" "$SCRIPT_DIR/steam-presence-error.log"

else
  echo "Unsupported OS ($OSTYPE). This script supports Linux and macOS only."
  exit 1
fi

if [ -d "$SCRIPT_DIR/venv" ]; then
  echo "Removing virtual environment..."
  rm -rf "$SCRIPT_DIR/venv"
fi

echo "Uninstallation completed. Delete $SCRIPT_DIR manually if you also want to remove config.json and data/."
