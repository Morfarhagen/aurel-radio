#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

echo "==> Installing system dependencies via pacman (CachyOS / Arch Linux)..."
sudo pacman -S --needed \
  python \
  python-gobject \
  python-cairo \
  gtk4 \
  gstreamer \
  gst-plugins-base \
  gst-plugins-good \
  gst-plugins-bad \
  gst-plugins-ugly \
  gst-libav

APP_DIR="$HOME/.local/share/aurel-radio"
BIN_DIR="$HOME/.local/bin"
DESKTOP_DIR="$HOME/.local/share/applications"
ICON_DIR="$HOME/.local/share/icons/hicolor/scalable/apps"

echo "==> Installing AUREL Radio into $APP_DIR..."
rm -rf "$APP_DIR"
mkdir -p "$APP_DIR" "$BIN_DIR" "$DESKTOP_DIR" "$ICON_DIR"
cp -R "$REPO_ROOT/aurel_radio" "$APP_DIR/"

cat <<EOF > "$BIN_DIR/aurel-radio"
#!/usr/bin/env bash
exec env PYTHONPATH="$APP_DIR\${PYTHONPATH:+:\$PYTHONPATH}" python3 -m aurel_radio "\$@"
EOF
chmod 755 "$BIN_DIR/aurel-radio"

sed "s|^Exec=aurel-radio$|Exec=$BIN_DIR/aurel-radio|" "$SCRIPT_DIR/aurel-radio.desktop" > "$DESKTOP_DIR/aurel-radio.desktop"
chmod 644 "$DESKTOP_DIR/aurel-radio.desktop"
install -m 644 "$SCRIPT_DIR/aurel-radio.svg" "$ICON_DIR/aurel-radio.svg"

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true
fi
if command -v kbuildsycoca6 >/dev/null 2>&1; then
  kbuildsycoca6 2>/dev/null || true
fi

echo "==> Done! Launch 'AUREL Radio' from your app menu or run: $BIN_DIR/aurel-radio"
