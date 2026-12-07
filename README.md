# huntsman-v3-linux

A small GNOME app for Linux to set the **actuation point**, **Rapid Trigger** and **Snap Tap** on
**Razer Huntsman V3 Pro** keyboards, the features that otherwise need Razer Synapse on Windows.

<p align="center">
  <img src="docs/screenshots/app-keys-actuation.png" width="49%" alt="Key map and actuation settings">
  <img src="docs/screenshots/app-rapid-trigger-snap-tap.png" width="49%" alt="Rapid Trigger and Snap Tap settings">
</p>

> **Unofficial.** Not made, endorsed or supported by Razer. It uses community reverse-engineered commands.
> Use at your own risk.

## Features

- Actuation point 0.1–4.0 mm, for all keys or per key (pick keys on a keyboard map)
- Rapid Trigger: on/off, press and release sensitivity (0.1–2.5 mm), per-key, continuous mode
- Snap Tap: one key pair (for example A + D)
- Re-applies your settings automatically at login

## Supported keyboards

| Keyboard | USB ID | Status |
|---|---|---|
| Huntsman V3 Pro TKL 8KHz | `1532:02D0` | ✅ Tested (firmware 1.04) |
| Huntsman V3 Pro | `1532:02A6` | 🔍 Read-only, needs a tester |
| Huntsman V3 Pro TKL | `1532:02A7` | 🔍 Read-only, needs a tester |
| Huntsman V3 Pro Mini | `1532:02B0` | 🔍 Read-only, needs a tester |
| Huntsman V3 Pro 8KHz | `1532:02CF` | 🔍 Read-only, needs a tester |

### Own one of the untested models?

Help get it supported. Run the **read-only** `./probe.sh` (it never changes anything) and open an
[Add support for my keyboard](https://github.com/matusdru-ai/huntsman-v3-linux/issues/new?template=new-model.yml)
issue. The full steps are in **[docs/ADDING_A_MODEL.md](docs/ADDING_A_MODEL.md)**.

## Install

You need Python 3 with GTK 4 and libadwaita bindings (preinstalled on most GNOME desktops).

```bash
git clone https://github.com/matusdru-ai/huntsman-v3-linux.git
cd huntsman-v3-linux
./install.sh
```

The installer copies the app to `~/.local/share/huntsman-v3-linux`, adds it to your app menu, and installs a
udev rule (needs `sudo` once) so your user can talk to the keyboard without root.

To remove it, run `./uninstall.sh`.

## Terminal

The installer also adds a `huntsman` command that uses the same settings as the app:

```bash
huntsman status                 # keyboard info and current settings
huntsman act 0.5                # all keys to 0.5 mm
huntsman act 0.3 wasd           # only W A S D
huntsman act reset              # remove per-key values
huntsman rt keys wasd           # Rapid Trigger on W A S D
huntsman rt sens 0.2            # press/release sensitivity
huntsman rt off
huntsman snap a d               # Snap Tap on A + D
huntsman snap off
huntsman apply                  # re-send settings after replugging
huntsman probe                  # read-only test report
```

## How it stays safe

- **Settings go to the keyboard's RAM only.** The app never writes the keyboard's saved onboard profiles,
  because flash writes haven't been verified on this model. Unplug and replug the keyboard to return to its
  saved settings.
- Because RAM is cleared on unplug, the app re-sends your settings at login. **After replugging, open the
  app and press "Apply to keyboard".**
- Only an allowlist of read commands and RAM-only write commands can ever be sent.
- Ins, Del, Home, End, PgUp and PgDn are fixed at 2.0 mm by the keyboard's firmware and can't be changed.

## Works alongside OpenRazer

This app talks to the keyboard's control interface directly through `hidraw` and works with or without
[OpenRazer](https://github.com/openrazer/openrazer) installed. Lighting is not handled here; use OpenRazer
for that.

If your OpenRazer version doesn't know your keyboard yet, **[docs/OPENRAZER_CUSTOM_MODEL.md](docs/OPENRAZER_CUSTOM_MODEL.md)**
explains how to add it locally for lighting and 8KHz polling rate, including how to recover if the
keyboard stops working.

## Credits

The protocol knowledge comes from these projects' reverse-engineering work:

- [samir777-eng/huntsman-for-mac](https://github.com/samir777-eng/huntsman-for-mac): command layout, key IDs, mm scale
- [janeblower/easyrazer](https://github.com/janeblower/easyrazer): command confirmation, RAM-only approach
- [kouok415/razer_driver](https://github.com/kouok415/razer_driver): protocol reference

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
