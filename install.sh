#!/bin/bash
# Installs huntsman-v3-linux for the current user. Needs sudo once, for the udev rule.
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/.local/share/huntsman-v3-linux"
APPS="$HOME/.local/share/applications"

python3 -c "import gi; gi.require_version('Gtk','4.0'); gi.require_version('Adw','1')" 2>/dev/null || {
  echo "Missing GTK4/libadwaita Python bindings. Install them first, e.g.:"
  echo "  Arch:   sudo pacman -S python-gobject gtk4 libadwaita"
  echo "  Fedora: sudo dnf install python3-gobject gtk4 libadwaita"
  echo "  Debian/Ubuntu: sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1"
  exit 1; }

mkdir -p "$DEST" "$APPS"
cp "$SRC"/huntsman_v3/hkcore.py "$SRC"/huntsman_v3/hkapp.py "$SRC"/huntsman_v3/probe.py "$SRC"/huntsman_v3/hkcli.py "$DEST"/

cat > "$APPS/huntsman-v3-linux.desktop" <<D
[Desktop Entry]
Type=Application
Name=Huntsman V3 Linux
Comment=Actuation, Rapid Trigger and Snap Tap for Razer Huntsman V3 Pro keyboards
Exec=python3 $DEST/hkapp.py
Icon=input-keyboard
Categories=Settings;HardwareSettings;
D
update-desktop-database "$APPS" 2>/dev/null || true

mkdir -p "$HOME/.local/bin"
ln -sf "$DEST/hkcli.py" "$HOME/.local/bin/huntsman"
chmod +x "$DEST/hkcli.py"
case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) echo "Note: add ~/.local/bin to your PATH to use the 'huntsman' command.";; esac

if ! cmp -s "$SRC/data/70-huntsman-v3-linux.rules" /etc/udev/rules.d/70-huntsman-v3-linux.rules; then
echo "Installing udev rule (needs sudo)..."
sudo install -m 644 "$SRC/data/70-huntsman-v3-linux.rules" /etc/udev/rules.d/
sudo udevadm control --reload
sudo udevadm trigger --subsystem-match=hidraw --action=change
fi

echo "Done. Open 'Huntsman V3 Linux' from your app menu, or run 'huntsman help' in a terminal."
