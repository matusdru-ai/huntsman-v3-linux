#!/bin/bash
set -uo pipefail
rm -rf "$HOME/.local/share/huntsman-v3-linux"
rm -f "$HOME/.local/bin/huntsman"
rm -f "$HOME/.local/share/applications/huntsman-v3-linux.desktop" "$HOME/.config/autostart/huntsman-v3-linux.desktop"
sudo rm -f /etc/udev/rules.d/70-huntsman-v3-linux.rules && sudo udevadm control --reload
echo "Removed. Your settings remain in ~/.config/huntsman-v3-linux (delete it if you like)."
echo "Unplug and replug the keyboard to return to its saved onboard settings."
