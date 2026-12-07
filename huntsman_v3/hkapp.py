#!/usr/bin/env python3
"""Huntsman V3 Pro TKL 8KHz control: actuation, Rapid Trigger, Snap Tap (RAM-only, re-applied at login).

  hkapp.py           open the window
  hkapp.py --apply   apply saved settings and exit (used at login)
"""
import json, os, sys, threading, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hkcore as hk

CONF_DIR = os.path.expanduser("~/.config/huntsman-v3-linux")
CONF = os.path.join(CONF_DIR, "config.json")
AUTOSTART = os.path.expanduser("~/.config/autostart/huntsman-v3-linux.desktop")
APP_PATH = os.path.abspath(__file__)

DEFAULT = {
    "actuation": {"default": 1.2, "per_key": {}},
    "rapid": {"enabled": False, "keys": [], "press": 0.5, "release": 0.5, "continuous": False},
    "snap": {"enabled": False, "a": hk.KEYS["A"], "b": hk.KEYS["D"]},
}

LAYOUT = [
    ["Esc", None, "F1", "F2", "F3", "F4", None, "F5", "F6", "F7", "F8", None, "F9", "F10", "F11", "F12", None,
     "PrtSc", "ScrLk", "Pause"],
    ["`", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "-", "=", "Backspace", None, "Ins", "Home", "PgUp"],
    ["Tab", "Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P", "[", "]", "\\", None, "Del", "End", "PgDn"],
    ["Caps", "A", "S", "D", "F", "G", "H", "J", "K", "L", ";", "'", "Enter"],
    ["LShift", "Z", "X", "C", "V", "B", "N", "M", ",", ".", "/", "RShift", None, None, "Up"],
    ["LCtrl", "LWin", "LAlt", "Space", "RAlt", "Menu", "RCtrl", None, "Left", "Down", "Right"],
]
WIDE = {"Backspace": 2, "Tab": 2, "\\": 2, "Caps": 2, "Enter": 2, "LShift": 3, "RShift": 3, "Space": 6,
        "LCtrl": 2, "RCtrl": 2}


def load_conf():
    try:
        with open(CONF) as f:
            c = json.load(f)
        for k, v in DEFAULT.items():
            c.setdefault(k, json.loads(json.dumps(v)))
            for kk, vv in v.items():
                c[k].setdefault(kk, vv)
        return c
    except (OSError, ValueError):
        return json.loads(json.dumps(DEFAULT))


def save_conf(c):
    os.makedirs(CONF_DIR, exist_ok=True)
    tmp = CONF + ".tmp"
    with open(tmp, "w") as f:
        json.dump(c, f, indent=2)
    os.replace(tmp, CONF)


def apply_conf(c, log=print):
    """Push the whole config to the keyboard's RAM. Returns list of problems."""
    problems = []
    kb = hk.Keyboard()
    try:
        act = c["actuation"]
        for name, kid in hk.KEYS.items():
            if kid in hk.FIXED_KEYS:
                continue
            mm = float(act["per_key"].get(str(kid), act["default"]))
            want = hk.mm_to_thr(mm)
            try:
                cur = kb.read_key(kid)
            except hk.DeviceError:
                continue                      # key not present on this board
            if cur[3] != want or cur[4] != max(1, want - hk.RELEASE_GAP):
                if kb.set_actuation([kid], mm):
                    problems.append(f"actuation on {name} did not stick")
        log("Actuation applied")

        r = c["rapid"]
        keymap = {kid: ((r["press"], r["release"]) if kid in r["keys"] else None)
                  for kid in hk.KEYS.values() if kid not in hk.FIXED_KEYS}
        kb.set_rapid_map(r["enabled"], keymap)
        kb.set_continuous(bool(r["enabled"] and r["continuous"]))
        log("Rapid Trigger applied")

        s = c["snap"]
        kb.set_snap_tap((s["a"], s["b"]) if s["enabled"] and s["a"] != s["b"] else None)
        log("Snap Tap applied")
    finally:
        kb.close()
    return problems


def set_autostart(on):
    if on:
        os.makedirs(os.path.dirname(AUTOSTART), exist_ok=True)
        with open(AUTOSTART, "w") as f:
            f.write("[Desktop Entry]\nType=Application\nName=Huntsman V3 Linux (apply settings)\n"
                    f"Exec=python3 {APP_PATH} --apply\nX-GNOME-Autostart-enabled=true\nNoDisplay=true\n")
    elif os.path.exists(AUTOSTART):
        os.remove(AUTOSTART)


def headless_apply():
    for _ in range(30):                       # keyboard may not be ready right at login
        try:
            probs = apply_conf(load_conf())
            for p in probs:
                print(p, file=sys.stderr)
            return 0 if not probs else 1
        except (hk.DeviceError, OSError) as e:
            err = e
            time.sleep(1)
    print(f"could not apply: {err}", file=sys.stderr)
    return 2


def run_gui():
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gtk, GLib

    css = Gtk.CssProvider()
    css.load_from_string("""
        .key { min-width: 34px; min-height: 30px; padding: 0 2px; font-size: 11px; }
        .key:checked { background: @accent_bg_color; color: @accent_fg_color; }
        .rt { box-shadow: inset 0 -3px 0 #e5a50a; }
        .custom { box-shadow: inset 0 3px 0 #33d17a; }
        .snap { box-shadow: inset 0 0 0 2px #c061cb; }
        .custom.rt { box-shadow: inset 0 3px 0 #33d17a, inset 0 -3px 0 #e5a50a; }
        .custom.snap { box-shadow: inset 0 3px 0 #33d17a, inset 0 0 0 2px #c061cb; }
        .rt.snap { box-shadow: inset 0 -3px 0 #e5a50a, inset 0 0 0 2px #c061cb; }
        .custom.rt.snap { box-shadow: inset 0 3px 0 #33d17a, inset 0 -3px 0 #e5a50a, inset 0 0 0 2px #c061cb; }
    """)

    class Win(Adw.ApplicationWindow):
        def __init__(self, app):
            super().__init__(application=app, title="Huntsman V3 Pro TKL 8KHz")
            Gtk.StyleContext.add_provider_for_display(self.get_display(), css,
                                                      Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            self.set_default_size(980, 860)
            self.c = load_conf()
            self.buttons = {}
            self.busy = False

            tv = Adw.ToolbarView()
            hb = Adw.HeaderBar()
            self.apply_btn = Gtk.Button(label="Apply to keyboard")
            self.apply_btn.add_css_class("suggested-action")
            self.apply_btn.connect("clicked", lambda *_: self.apply())
            hb.pack_end(self.apply_btn)
            tv.add_top_bar(hb)
            self.toast = Adw.ToastOverlay()
            scroll = Gtk.ScrolledWindow(vexpand=True)
            page = Adw.PreferencesPage()
            scroll.set_child(page)
            self.toast.set_child(scroll)
            tv.set_content(self.toast)
            self.set_content(tv)

            # ---- status ----
            g = Adw.PreferencesGroup(title="Keyboard")
            self.status = Adw.ActionRow(title="Connecting…")
            g.add(self.status)
            auto = Adw.SwitchRow(title="Apply these settings at login",
                                 subtitle="Settings live in the keyboard's RAM, so they're re-sent each login. "
                                          "After unplugging, press Apply again.")
            auto.set_active(os.path.exists(AUTOSTART))
            auto.connect("notify::active", lambda r, _: set_autostart(r.get_active()))
            g.add(auto)
            page.add(g)

            # ---- key grid ----
            g = Adw.PreferencesGroup(title="Keys",
                                     description="Select keys for per-key actuation or Rapid Trigger. "
                                                 "Green top = custom actuation, yellow bottom = Rapid Trigger, "
                                                 "purple outline = Snap Tap pair.")
            grid_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, margin_top=6, margin_bottom=6)
            for row in LAYOUT:
                hbx = Gtk.Box(spacing=3)
                for name in row:
                    if name is None:
                        hbx.append(Gtk.Box(width_request=14))
                        continue
                    b = Gtk.ToggleButton(label=name)
                    b.add_css_class("key")
                    b.set_size_request(34 * WIDE.get(name, 1) + 3 * (WIDE.get(name, 1) - 1), 30)
                    if hk.KEYS[name] in hk.FIXED_KEYS:
                        b.set_sensitive(False)
                        b.set_tooltip_text("Fixed at 2.0 mm by the keyboard")
                    else:
                        self.buttons[hk.KEYS[name]] = b
                    hbx.append(b)
                grid_box.append(hbx)
            sel = Gtk.Box(spacing=6, margin_top=6)
            for label, fn in [("WASD", lambda: self.select([hk.KEYS[k] for k in "WASD"])),
                              ("All", lambda: self.select(list(self.buttons))),
                              ("None", lambda: self.select([]))]:
                bb = Gtk.Button(label=label)
                bb.connect("clicked", lambda _b, f=fn: f())
                sel.append(bb)
            grid_box.append(sel)
            g.add(grid_box)
            page.add(g)

            # ---- actuation ----
            g = Adw.PreferencesGroup(title="Actuation point",
                                     description="How far a key travels before it registers (0.1–4.0 mm). "
                                                 "Factory is 1.2 mm.")
            self.act_default = self._mm_row(g, "All keys", 0.1, 4.0, self.c["actuation"]["default"])
            row = Adw.ActionRow(title="Apply")
            b1 = Gtk.Button(label="Set all keys", valign=Gtk.Align.CENTER)
            b1.connect("clicked", lambda *_: self.act_all())
            row.add_suffix(b1)
            g.add(row)
            self.act_sel = self._mm_row(g, "Selected keys", 0.1, 4.0, 1.0)
            row = Adw.ActionRow(title="Per-key")
            b2 = Gtk.Button(label="Set selected", valign=Gtk.Align.CENTER)
            b2.connect("clicked", lambda *_: self.act_selected())
            b3 = Gtk.Button(label="Reset selected", valign=Gtk.Align.CENTER)
            b3.connect("clicked", lambda *_: self.act_reset_selected())
            row.add_suffix(b3)
            row.add_suffix(b2)
            g.add(row)
            page.add(g)

            # ---- rapid trigger ----
            r = self.c["rapid"]
            g = Adw.PreferencesGroup(title="Rapid Trigger",
                                     description="Key resets as soon as it moves up by the release distance, and "
                                                 "re-fires when it moves down by the press distance.")
            self.rt_on = Adw.SwitchRow(title="Enable Rapid Trigger")
            self.rt_on.set_active(r["enabled"])
            g.add(self.rt_on)
            self.rt_press = self._mm_row(g, "Press sensitivity", 0.1, 2.5, r["press"])
            self.rt_rel = self._mm_row(g, "Release sensitivity", 0.1, 2.5, r["release"])
            self.rt_cont = Adw.SwitchRow(title="Continuous mode",
                                         subtitle="Stay in Rapid Trigger for the whole press, not only below "
                                                  "the actuation point")
            self.rt_cont.set_active(r["continuous"])
            g.add(self.rt_cont)
            row = Adw.ActionRow(title="Keys using Rapid Trigger")
            self.rt_count = Gtk.Label()
            row.add_suffix(self.rt_count)
            b4 = Gtk.Button(label="Use selected", valign=Gtk.Align.CENTER)
            b4.connect("clicked", lambda *_: self.rt_use_selected())
            row.add_suffix(b4)
            g.add(row)
            page.add(g)

            # ---- snap tap ----
            s = self.c["snap"]
            g = Adw.PreferencesGroup(title="Snap Tap",
                                     description="Of the two keys, the last one pressed wins (one pair).")
            self.snap_on = Adw.SwitchRow(title="Enable Snap Tap")
            self.snap_on.set_active(s["enabled"])
            g.add(self.snap_on)
            names = sorted(hk.KEYS, key=lambda n: hk.KEYS[n])
            self.snap_names = names
            self.snap_a = Adw.ComboRow(title="First key", model=Gtk.StringList.new(names))
            self.snap_b = Adw.ComboRow(title="Second key", model=Gtk.StringList.new(names))
            self.snap_a.set_selected(names.index(hk.KEY_NAMES.get(s["a"], "A")))
            self.snap_b.set_selected(names.index(hk.KEY_NAMES.get(s["b"], "D")))
            for w in (self.snap_a, self.snap_b, self.snap_on):
                w.connect("notify", lambda *_: self.refresh_marks())
            g.add(self.snap_a)
            g.add(self.snap_b)
            page.add(g)

            self.refresh_marks()
            threading.Thread(target=self.probe, daemon=True).start()

        def _mm_row(self, group, title, lo, hi, val):
            row = Adw.SpinRow.new_with_range(lo, hi, 0.1)
            row.set_digits(1)
            row.set_title(title)
            row.set_subtitle("mm")
            row.set_value(val)
            group.add(row)
            return row

        def selected(self):
            return [k for k, b in self.buttons.items() if b.get_active()]

        def select(self, keys):
            for k, b in self.buttons.items():
                b.set_active(k in keys)

        def refresh_marks(self):
            pk = self.c["actuation"]["per_key"]
            snap = {self._snap_id(self.snap_a), self._snap_id(self.snap_b)} if self.snap_on.get_active() else set()
            for k, b in self.buttons.items():
                for cls, on in (("custom", str(k) in pk), ("rt", k in self.c["rapid"]["keys"]),
                                ("snap", k in snap)):
                    (b.add_css_class if on else b.remove_css_class)(cls)
                mm = pk.get(str(k), self.c["actuation"]["default"])
                tip = f"Actuation {mm:.1f} mm"
                if k in self.c["rapid"]["keys"]:
                    tip += " · Rapid Trigger"
                b.set_tooltip_text(tip)
            self.rt_count.set_label(f"{len(self.c['rapid']['keys'])} keys")

        def _snap_id(self, combo):
            return hk.KEYS[self.snap_names[combo.get_selected()]]

        def act_all(self):
            self.c["actuation"]["default"] = round(self.act_default.get_value(), 1)
            self.c["actuation"]["per_key"] = {}
            self.refresh_marks()
            self.apply()

        def act_selected(self):
            keys = self.selected()
            if not keys:
                return self.say("Select some keys first")
            for k in keys:
                self.c["actuation"]["per_key"][str(k)] = round(self.act_sel.get_value(), 1)
            self.refresh_marks()
            self.apply()

        def act_reset_selected(self):
            for k in self.selected():
                self.c["actuation"]["per_key"].pop(str(k), None)
            self.refresh_marks()
            self.apply()

        def rt_use_selected(self):
            self.c["rapid"]["keys"] = self.selected()
            if self.c["rapid"]["keys"]:
                self.rt_on.set_active(True)
            self.refresh_marks()

        def collect(self):
            r = self.c["rapid"]
            r["enabled"] = self.rt_on.get_active()
            r["press"] = round(self.rt_press.get_value(), 1)
            r["release"] = round(self.rt_rel.get_value(), 1)
            r["continuous"] = self.rt_cont.get_active()
            s = self.c["snap"]
            s["enabled"] = self.snap_on.get_active()
            s["a"], s["b"] = self._snap_id(self.snap_a), self._snap_id(self.snap_b)
            self.c["actuation"]["default"] = round(self.act_default.get_value(), 1)

        def say(self, text):
            self.toast.add_toast(Adw.Toast(title=text, timeout=3))

        def probe(self):
            try:
                kb = hk.Keyboard()
                fw, prof = kb.firmware(), kb.active_profile()
                live = {}
                for k in self.buttons:
                    try:
                        live[k] = kb.read_points(k)[0]
                    except hk.DeviceError:
                        pass
                kb.close()
                GLib.idle_add(self.status.set_title, f"{kb.name} · firmware {fw} · onboard profile {prof}")
                if kb.tested:
                    GLib.idle_add(self.status.set_subtitle, "Changes go to the keyboard's RAM only; the saved "
                                                            "onboard profile is never written.")
                else:
                    GLib.idle_add(self.status.set_subtitle, "This model is untested, so the app is read-only. "
                                                            "Run probe.sh and open an issue to get it added.")
                    GLib.idle_add(self.apply_btn.set_sensitive, False)
                    self.busy = True            # keep Apply disabled
                for k, mm in live.items():
                    GLib.idle_add(self.buttons[k].set_tooltip_text, f"Now on keyboard: {mm:.1f} mm")
            except Exception as e:
                GLib.idle_add(self.status.set_title, f"Not connected: {e}")

        def apply(self):
            if self.busy:
                return
            if self.snap_on.get_active() and self._snap_id(self.snap_a) == self._snap_id(self.snap_b):
                return self.say("Snap Tap needs two different keys")
            self.collect()
            save_conf(self.c)
            self.busy = True
            self.apply_btn.set_sensitive(False)
            self.apply_btn.set_label("Applying…")

            def work():
                try:
                    probs = apply_conf(self.c, log=lambda m: None)
                    msg = "Applied" if not probs else "; ".join(probs[:3])
                except Exception as e:
                    msg = f"Failed: {e}"
                GLib.idle_add(done, msg)

            def done(msg):
                self.busy = False
                self.apply_btn.set_sensitive(True)
                self.apply_btn.set_label("Apply to keyboard")
                self.say(msg)
                self.refresh_marks()

            threading.Thread(target=work, daemon=True).start()

    app = Adw.Application(application_id="io.github.huntsman_v3_linux")
    app.connect("activate", lambda a: Win(a).present())
    return app.run([sys.argv[0]])


if __name__ == "__main__":
    sys.exit(headless_apply() if "--apply" in sys.argv else run_gui())
