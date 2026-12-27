#!/usr/bin/env bash
# Linux installer (user-level, no sudo). Re-run it to update: settings,
# history and logs are kept.
#   ./install.sh               install or update
#   ./install.sh --uninstall   remove the app (downloads are kept)
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
APP="$DATA/mdpr"
BIN="$HOME/.local/bin"
DESKTOP="$DATA/applications/mdpr.desktop"
ICON="$DATA/icons/hicolor/256x256/apps/mdpr.png"

case "${1:-}" in
    "") ;;
    --uninstall)
        rm -rf -- "$APP"
        rm -f -- "$BIN/mdpr" "$BIN/mdpr-cli" "$DESKTOP" "$ICON"
        echo "Removed. Your downloaded files were not touched."
        exit 0 ;;
    *) echo "Usage: $0 [--uninstall]" >&2; exit 2 ;;
esac

PY=""
for c in python3 python3.14 python3.13 python3.12 python3.11; do
    if command -v "$c" >/dev/null && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
        PY="$c"; break
    fi
done
[ -n "$PY" ] || { echo "Python 3.11 or newer is required." >&2; exit 1; }
"$PY" -c 'import ensurepip, venv' 2>/dev/null || {
    echo "The Python venv module is missing. On Debian/Ubuntu/Zorin: sudo apt install python3-venv" >&2
    exit 1
}

echo "==> Copying the app to $APP"
mkdir -p "$APP" "$BIN" "$(dirname "$DESKTOP")" "$(dirname "$ICON")"
for item in src tools assets; do
    rm -rf -- "${APP:?}/$item"
    cp -r -- "$SRC/$item" "$APP/$item"
done
cp -- "$SRC/run.sh" "$SRC/requirements.txt" "$SRC/LICENSE" "$APP/"
chmod +x "$APP/run.sh"
rm -f -- "$APP/assets/demo.mp4"

echo "==> Installing dependencies"
[ -x "$APP/venv/bin/python" ] || "$PY" -m venv --clear "$APP/venv"
"$APP/venv/bin/python" -m pip install --quiet --upgrade pip
"$APP/venv/bin/python" -m pip install --quiet -r "$APP/requirements.txt"

echo "==> Checking that it loads"
(cd "$APP" && QT_QPA_PLATFORM=offscreen ./venv/bin/python -c 'import lxml, socks, src.main')

ln -sfn -- "$APP/run.sh" "$BIN/mdpr"
printf '#!/bin/sh\nexec "%s/run.sh" --cli "$@"\n' "$APP" > "$BIN/mdpr-cli"
chmod +x "$BIN/mdpr-cli"
cp -- "$APP/assets/icon.png" "$ICON"
cat > "$DESKTOP" <<EOF
[Desktop Entry]
Type=Application
Name=Mega Proxy Downloader
Comment=Download Mega.nz files through rotating proxies
Exec="$APP/run.sh"
Icon=mdpr
Terminal=false
Categories=Network;FileTransfer;
StartupWMClass=mdpr
EOF
command -v update-desktop-database >/dev/null && update-desktop-database -q "$(dirname "$DESKTOP")" || true

# Qt needs this library on X11; without it the window does not open there.
ldconfig -p 2>/dev/null | grep libxcb-cursor.so.0 >/dev/null ||
    echo "NOTE: if the window does not open: sudo apt install libxcb-cursor0"

echo
echo "Done. Open \"Mega Proxy Downloader\" from the applications menu, or run:"
echo "    $BIN/mdpr"
