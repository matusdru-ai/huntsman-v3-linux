# Adding support for your keyboard

Only the **Huntsman V3 Pro TKL 8KHz** (`1532:02D0`) is tested. These models are detected but **read-only**
until someone with the keyboard confirms they work:

| Model | USB ID |
|---|---|
| Huntsman V3 Pro | `1532:02A6` |
| Huntsman V3 Pro TKL | `1532:02A7` |
| Huntsman V3 Pro Mini | `1532:02B0` |
| Huntsman V3 Pro 8KHz | `1532:02CF` |

If you own one, you can get it supported in about 10 minutes. Nothing in steps 1–3 changes your keyboard.

## 1. Install and run the probe

```bash
git clone https://github.com/matusdru-ai/huntsman-v3-linux.git
cd huntsman-v3-linux
./install.sh
./probe.sh > probe-before.md
```

`probe.sh` is **read-only**. It asks the keyboard for its firmware version, active profile and each key's
actuation data, and it checks that each key reports the right keycode, which proves the app's key
numbering matches your model.

Look at the **Summary** in `probe-before.md`:

- **"0 mismatched"**: the key numbering is right. Continue.
- **Mismatches**: still continue; list them in your issue.
- **"Could not open the keyboard"** with your model listed under Razer USB devices: your USB ID isn't in the
  app yet. Open an issue with the output anyway.
- **"did not answer basic read commands"**: try `./probe.sh --interface 0` (and 1, 2, 4, 5) and include
  every result.

Find your USB ID with `lsusb | grep -i razer` if you're unsure.

## 2. Hotkey check

This proves the app reads the **live** settings correctly.

1. Use the keyboard's built-in actuation hotkey (check Razer's manual for your model; on the TKL 8KHz it's
   `Fn` + `Tab`), set a clearly different depth such as 2.0 mm, and press `Esc` to save.
2. Run `./probe.sh > probe-after.md`.
3. Compare: the press/release numbers of the keys should have changed to roughly the depth you set
   (raw 76 ≈ 1.2 mm, 128 ≈ 2.0 mm).
4. Set it back with the hotkey afterwards if you like.

## 3. Open an issue

Use the **[Add support for my keyboard](https://github.com/matusdru-ai/huntsman-v3-linux/issues/new?template=new-model.yml)**
form and paste both probe outputs.

## 4. Write test (when asked)

Once the reads look right, a maintainer will ask you to try one **RAM-only** write: change one key's
actuation, read it back, then restore it. RAM writes are undone by unplugging the keyboard, and this app
never writes the keyboard's saved onboard profiles.

---

## For maintainers: enabling a model

1. In `huntsman_v3/hkcore.py`, set the model's entry in `MODELS` to `True` only after a confirmed probe,
   hotkey check and RAM write test.
2. If some keys ignore writes (like Ins/Del/Home/End/PgUp/PgDn on the TKL 8KHz), add them to
   `FIXED_KEYS`. This is currently global; make it per-model if another model differs.
3. If the layout differs (full-size numpad, Mini), the app's key map (`LAYOUT` in `hkapp.py`) needs
   that model's keys. Numpad key IDs are in the
   [huntsman-for-mac keymap](https://github.com/samir777-eng/huntsman-for-mac/blob/master/keymap.json).
4. Add the USB ID to `data/70-huntsman-v3-linux.rules` if it's new.
5. Credit the tester in the release notes.

Never add commands outside the allowlist in `hkcore.py` without evidence, and never write to onboard
profiles 1–5: those writes are unverified on every model here.
