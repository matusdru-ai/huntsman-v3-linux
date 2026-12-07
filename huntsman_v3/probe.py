#!/usr/bin/env python3
"""READ-ONLY probe for Razer Huntsman V3 Pro keyboards.

Sends only read commands (firmware, active profile, per-key actuation). It never changes anything on the
keyboard. Prints a Markdown report to paste into a GitHub issue ("Add support for my keyboard").
"""
import argparse, glob, os, platform, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hkcore as hk

# Standard USB HID keyboard usage codes, used to check the key numbering is right for this model.
_letters = {c: 0x04 + i for i, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ")}
_digits = {str((i + 1) % 10): 0x1E + i for i in range(10)}
EXPECTED_USAGE = {**_letters, **_digits,
                  "Enter": 0x28, "Esc": 0x29, "Backspace": 0x2A, "Tab": 0x2B, "Space": 0x2C, "-": 0x2D, "=": 0x2E,
                  "[": 0x2F, "]": 0x30, "\\": 0x31, ";": 0x33, "'": 0x34, "`": 0x35, ",": 0x36, ".": 0x37,
                  "/": 0x38, "Caps": 0x39, **{f"F{i}": 0x39 + i for i in range(1, 13)}, "PrtSc": 0x46,
                  "ScrLk": 0x47, "Pause": 0x48, "Ins": 0x49, "Home": 0x4A, "PgUp": 0x4B, "Del": 0x4C,
                  "End": 0x4D, "PgDn": 0x4E, "Right": 0x4F, "Left": 0x50, "Down": 0x51, "Up": 0x52, "Menu": 0x65}


def razer_devices():
    out = []
    for d in sorted(glob.glob("/sys/bus/usb/devices/*")):
        try:
            if open(os.path.join(d, "idVendor")).read().strip() != "1532":
                continue
            pid = open(os.path.join(d, "idProduct")).read().strip()
            name = open(os.path.join(d, "product")).read().strip() if os.path.exists(os.path.join(d, "product")) else "?"
            out.append((pid, name))
        except OSError:
            pass
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--interface", type=int, default=3, help="USB interface to talk to (default 3)")
    a = ap.parse_args()

    print("## Huntsman V3 probe report (read-only)\n")
    print(f"- OS: {platform.platform()}")
    print(f"- Razer USB devices: {', '.join(f'`1532:{p}` {n}' for p, n in razer_devices()) or 'none'}")

    try:
        kb = hk.Keyboard(a.interface)
    except hk.DeviceError as e:
        print(f"\n**Could not open the keyboard:** {e}")
        if "permission" in str(e).lower():
            print("\nRun `./install.sh` first (it adds the access rule), or run `sudo ./probe.sh`.")
        else:
            print("\nIf your Huntsman V3 model is listed above but not detected, its USB ID isn't in the "
                  "app yet. Please include this report in your issue anyway.")
        return 1

    print(f"- Model: **{kb.name}** (`1532:{kb.pid:04x}`), tested: {'yes' if kb.tested else 'no'}")
    print(f"- Control node: `{kb.dev}` (interface {a.interface})")
    try:
        print(f"- Firmware: `{kb.firmware()}`")
        prof = kb.active_profile()
        print(f"- Active onboard profile: `{prof}`")
    except hk.DeviceError as e:
        print(f"\n**The keyboard did not answer basic read commands:** {e}")
        print("\nTry another interface: `./probe.sh --interface 0` (also 1, 2, 4, 5) and include each result.")
        return 1

    rows, ok, bad, missing = [], 0, [], []
    for name, kid in hk.KEYS.items():
        try:
            raw = kb.read_key(kid, hk.LIVE)
        except hk.DeviceError as e:
            missing.append(name)
            continue
        usage = raw[8] if len(raw) > 8 and raw[6] >= 2 else None
        exp = EXPECTED_USAGE.get(name)
        verdict = ""
        if exp is not None:
            if usage == exp:
                ok += 1
                verdict = "ok"
            else:
                bad.append(name)
                verdict = f"MISMATCH (expected {exp:02x})"
        rows.append(f"| {name} | {kid} | {raw[3]} / {raw[4]} | {hk.thr_to_mm(raw[3])} / {hk.thr_to_mm(raw[4])} "
                     f"| `{bytes(raw).hex()}` | {verdict} |")
    kb.close()

    print("\n### Summary\n")
    print(f"- Keys answering: {len(rows)}; keycode check: **{ok} ok**, {len(bad)} mismatched")
    if bad:
        print(f"- Mismatched: {', '.join(bad)}")
    if missing:
        print(f"- Not answering (may not exist on this layout): {', '.join(missing)}")
    print("\n<details><summary>Per-key data</summary>\n")
    print("| Key | ID | Press / release (raw) | mm | Raw data | Keycode |")
    print("|---|---|---|---|---|---|")
    print("\n".join(rows))
    print("\n</details>")
    return 0


if __name__ == "__main__":
    sys.exit(main())
