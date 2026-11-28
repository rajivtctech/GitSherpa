#!/bin/sh
# Install Sherpa for Git for the current user (no administrator rights needed).
# Copies the program to ~/.local/bin and adds a menu entry and icon.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
BIN="$HOME/.local/bin"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICONS="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/256x256/apps"
mkdir -p "$BIN" "$APPS" "$ICONS"
cp "$HERE/gitsherpa" "$BIN/gitsherpa"
chmod 755 "$BIN/gitsherpa"
cp "$HERE/gitsherpa.png" "$ICONS/gitsherpa.png"
sed "s|^Exec=gitsherpa|Exec=$BIN/gitsherpa|" "$HERE/gitsherpa.desktop" > "$APPS/gitsherpa.desktop"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS" 2>/dev/null || true
echo "Installed: $BIN/gitsherpa"
echo "Start it from your applications menu (Development > Sherpa for Git), or run: gitsherpa"
case ":$PATH:" in *":$BIN:"*) ;; *) echo "Note: $BIN is not on your PATH; the menu entry works anyway." ;; esac
