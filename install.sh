#!/bin/sh
# Handglass installer for Linux.
#   curl -LsSf https://raw.githubusercontent.com/ChinesePrince07/handglass/main/install.sh | sh
# Installs uv (if needed) and Handglass into your home folder, and adds an app-menu entry.
set -eu
repo="https://github.com/ChinesePrince07/handglass"

printf '\n  Handglass  -  your iPhone, on your PC\n\n'

# 1. uv: a small Python manager that brings its own Python.
if ! command -v uv >/dev/null 2>&1; then
    echo "  Installing uv (Python manager)..."
    curl -LsSf https://astral.sh/uv/install.sh | sh >/dev/null 2>&1
    PATH="$HOME/.local/bin:$PATH"
fi

# 2. Handglass (stop a running copy first so the upgrade can replace it).
echo "  Installing Handglass..."
pkill -f "uv/tools/handglass/" 2>/dev/null || true
uv tool install --force --quiet --python 3.13 "git+$repo"
bin="$(uv tool dir --bin)"

# 3. App-menu entry with the Handglass icon.
icon="$(find "$(uv tool dir)/handglass" -path '*handglass/web/icon.png' 2>/dev/null | head -n 1)"
apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$apps"
cat > "$apps/handglass.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Handglass
Comment=Mirror and control your iPhone
Exec=$bin/handglass-app
Icon=$icon
Terminal=false
Categories=Utility;
EOF

# 4. USB needs usbmuxd (direct connections with --host don't).
if [ ! -e /var/run/usbmuxd ]; then
    echo
    echo "  For USB, install usbmuxd:  sudo apt install usbmuxd   (Fedora: sudo dnf install usbmuxd)"
fi

echo
echo "  Done. Next:"
echo "   1. Plug your iPhone in, unlock it and tap Trust."
echo "   2. Turn on Developer Mode (Settings > Privacy & Security > Developer Mode), restart the iPhone."
echo "   3. Open Handglass from your app menu, or run: handglass    Stuck? run: handglass doctor"
echo
