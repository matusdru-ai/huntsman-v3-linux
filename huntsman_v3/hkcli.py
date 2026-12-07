#!/usr/bin/env python3
"""huntsman: terminal control for Razer Huntsman V3 Pro keyboards (same settings as the app).

  huntsman status                       show keyboard and saved settings
  huntsman act 0.5                      all keys to 0.5 mm
  huntsman act 0.3 W A S D              only these keys (also: wasd)
  huntsman act reset [KEYS...]          back to the all-keys value (all custom keys if none given)
  huntsman rt on | off                  Rapid Trigger on/off
  huntsman rt keys wasd                 which keys use Rapid Trigger
  huntsman rt sens 0.3 [0.3]            press [release] sensitivity in mm (0.1-2.5)
  huntsman rt cont on | off             continuous mode
  huntsman snap A D | off               Snap Tap pair
  huntsman apply                        re-send saved settings (e.g. after replugging)
  huntsman probe                        read-only test report

Every change is saved and applied to the keyboard's RAM straight away.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import hkcore as hk
from hkapp import apply_conf, load_conf, save_conf

LOWER = {k.lower(): v for k, v in hk.KEYS.items()}


def keys_from(args):
    out = []
    for a in args:
        if a.lower() == "wasd":
            out += [hk.KEYS[c] for c in "WASD"]
        elif a.lower() in LOWER:
            out.append(LOWER[a.lower()])
        else:
            sys.exit(f"unknown key '{a}'. Keys: {' '.join(hk.KEYS)}")
    for k in out:
        if k in hk.FIXED_KEYS:
            sys.exit(f"{hk.KEY_NAMES[k]} is fixed at 2.0 mm by the keyboard")
    return list(dict.fromkeys(out))


def mm(val, lo, hi):
    try:
        v = round(float(val.replace(",", ".")), 1)
    except ValueError:
        sys.exit(f"'{val}' is not a number")
    if not lo <= v <= hi:
        sys.exit(f"{v} mm is outside {lo}-{hi} mm")
    return v


def onoff(v):
    if v not in ("on", "off"):
        sys.exit("use 'on' or 'off'")
    return v == "on"


def names(ids):
    return " ".join(hk.KEY_NAMES[k] for k in ids) or "none"


def status(c):
    try:
        kb = hk.Keyboard()
        print(f"{kb.name} · firmware {kb.firmware()} · {'tested' if kb.tested else 'UNTESTED (read-only)'}")
        live = {}
        for k in hk.KEYS.values():
            try:
                live.setdefault(hk.thr_to_mm(kb.read_key(k)[3]), []).append(k)
            except hk.DeviceError:
                pass
        kb.close()
        print("On keyboard now:")
        for v, ks in sorted(live.items(), key=lambda x: -len(x[1])):
            print(f"  {v:.1f} mm: {len(ks)} keys" + (f" ({names(ks)})" if len(ks) <= 10 else ""))
    except hk.DeviceError as e:
        print(f"Keyboard: {e}")
    a, r, s = c["actuation"], c["rapid"], c["snap"]
    print("Saved settings:")
    print(f"  Actuation: {a['default']} mm all keys" +
          "".join(f", {hk.KEY_NAMES[int(k)]} {v}" for k, v in a["per_key"].items()))
    print(f"  Rapid Trigger: {'on' if r['enabled'] else 'off'} · keys {names(r['keys'])} · "
          f"press {r['press']} / release {r['release']} mm · continuous {'on' if r['continuous'] else 'off'}")
    print(f"  Snap Tap: " + (f"{hk.KEY_NAMES[s['a']]} + {hk.KEY_NAMES[s['b']]}" if s["enabled"] else "off"))


def main(argv):
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__.strip())
        return 0
    cmd, args = argv[0], argv[1:]
    c = load_conf()

    if cmd == "status":
        status(c)
        return 0
    if cmd == "probe":
        import probe
        sys.argv = ["probe"] + args
        return probe.main()
    if cmd == "apply":
        pass
    elif cmd in ("act", "actuation"):
        if not args:
            sys.exit("usage: huntsman act <mm|reset> [KEYS...]")
        if args[0] == "reset":
            if args[1:]:
                for k in keys_from(args[1:]):
                    c["actuation"]["per_key"].pop(str(k), None)
            else:
                c["actuation"]["per_key"] = {}
        else:
            v = mm(args[0], 0.1, 4.0)
            if args[1:]:
                for k in keys_from(args[1:]):
                    c["actuation"]["per_key"][str(k)] = v
            else:
                c["actuation"]["default"] = v
                c["actuation"]["per_key"] = {}
    elif cmd == "rt":
        r = c["rapid"]
        if args[:1] in (["on"], ["off"]):
            r["enabled"] = onoff(args[0])
            if r["enabled"] and not r["keys"]:
                r["keys"] = keys_from(["wasd"])
                print("No Rapid Trigger keys set yet, using WASD")
        elif args[:1] == ["keys"] and args[1:]:
            r["keys"] = keys_from(args[1:])
            r["enabled"] = True
        elif args[:1] == ["sens"] and args[1:]:
            r["press"] = mm(args[1], 0.1, 2.5)
            r["release"] = mm(args[2], 0.1, 2.5) if args[2:] else r["press"]
        elif args[:1] == ["cont"] and args[1:]:
            r["continuous"] = onoff(args[1])
        else:
            sys.exit("usage: huntsman rt on|off | keys KEYS... | sens PRESS [RELEASE] | cont on|off")
    elif cmd == "snap":
        if args == ["off"]:
            c["snap"]["enabled"] = False
        elif len(args) == 2:
            a, b = keys_from(args) if len(set(a.lower() for a in args)) == 2 else sys.exit("pick two different keys")
            c["snap"].update(enabled=True, a=a, b=b)
        else:
            sys.exit("usage: huntsman snap KEY KEY | off")
    else:
        sys.exit(f"unknown command '{cmd}'. Run 'huntsman help'.")

    save_conf(c)
    try:
        probs = apply_conf(c, log=lambda m: None)
    except (hk.DeviceError, OSError) as e:
        print(f"Saved, but not applied: {e}", file=sys.stderr)
        return 1
    for p in probs:
        print(p, file=sys.stderr)
    print("Applied" if not probs else "Applied with problems")
    return 1 if probs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
