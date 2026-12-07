# Lighting and polling rate for an unsupported model (OpenRazer)

This app handles actuation, Rapid Trigger and Snap Tap. **Lighting and polling rate** come from
[OpenRazer](https://github.com/openrazer/openrazer). If your keyboard is newer than your OpenRazer
version, you can add it locally by treating it like its closest supported sibling. The TKL 8KHz
(`02D0`) was added this way, as a copy of the V3 Pro TKL (`02A7`).

> **Best option:** check whether a newer OpenRazer release supports your model, or ask upstream.
> A local patch modifies a kernel module. Done wrong, **your keyboard can stop working** (see Recovery).
> Read this whole page first.

## Before you start: have a backup keyboard

If anything goes wrong, you'll need to type a password. Turn on GNOME's on-screen keyboard
(Settings → Accessibility → Typing → Screen Keyboard) or keep a second USB keyboard nearby.

## How it can break

OpenRazer's udev rule takes your keyboard away from the normal keyboard driver and hands it to
`razerkbd`. If your USB ID is in the **udev rule** but the **loaded `razerkbd` module doesn't know it**
(for example, the source was patched but never rebuilt), the handover fails and the keyboard is left with
**no driver at all**: it stops typing, and replugging doesn't help.

So the rule is: **only add your ID to the udev rule after the rebuilt module is confirmed to contain it.**

## Steps

### 1. Find your IDs

```bash
lsusb | grep -i razer          # e.g. 1532:02d0 Razer Huntsman V3 Pro Tenkeyless 8KHz
```

Pick the closest supported sibling from `razerkbd_driver.h` in the OpenRazer driver source
(usually `/usr/src/openrazer-driver-<version>/driver/` with the DKMS package).

### 2. Patch the driver source

In `razerkbd_driver.h`, add a define next to the sibling's:

```c
#define USB_DEVICE_ID_RAZER_HUNTSMAN_V3_PRO_TKL_8KHZ 0x02D0
```

In `razerkbd_driver.c`:

- Add a `case` with the device name in `razer_attr_read_device_type`.
- Everywhere the sibling's `case USB_DEVICE_ID_...:` appears in a `switch`, add your ID right after it, so
  your model follows the same code paths.
- Add `{ HID_USB_DEVICE(USB_VENDOR_ID_RAZER, USB_DEVICE_ID_...) },` to the `razer_devices[]` table.

### 3. Build and verify **before** touching udev

```bash
sudo dkms build openrazer-driver/<version> -k "$(uname -r)" --force
sudo dkms install openrazer-driver/<version> -k "$(uname -r)" --force
modinfo razerkbd | grep -i 02d0      # MUST print an alias line with your ID
```

If your kernel was built with clang (CachyOS and some others), DKMS handles it. For manual test builds,
add `LLVM=1` to `make`.

Repeat the DKMS steps for every installed kernel (`dkms status` lists them), or the other kernel will
boot with a module that doesn't know your keyboard.

### 4. Load the new module

```bash
sudo modprobe -r razerkbd && sudo modprobe razerkbd
modinfo -F filename razerkbd         # should be the freshly built one
```

### 5. Now add your ID to the udev rule

Append your ID (lowercase) to the `ATTRS{idProduct}=="…"` list in OpenRazer's `99-razer.rules`
(`/usr/lib/udev/rules.d/` on most distros), then reload and replug:

```bash
sudo udevadm control --reload
# unplug and replug the keyboard
```

### 6. Daemon support

In the daemon's `openrazer_daemon/hardware/keyboards.py`, add a class that copies the sibling:

```python
class RazerHuntsmanV3ProTKL8KHz(RazerHuntsmanV3ProTKL):
    EVENT_FILE_REGEX = re.compile(r'.*Razer_Huntsman_V3_Pro_Tenkeyless_8KHz.*-event-kbd')
    USB_PID = 0x02D0
```

The regex must match your keyboard's entry in `/dev/input/by-id/`. Then restart the daemon:
`systemctl --user restart openrazer-daemon`.

### 7. Polling rate (optional)

Some siblings (like the V3 Pro TKL) don't expose polling rate in OpenRazer. 8KHz Razer keyboards answer
the same polling command the BlackWidow V4 uses (`razer_chroma_misc_get/set_polling_rate2`, transaction ID
`0x1f`). To enable it, add your ID to the `case` lists in `razer_attr_read_poll_rate` and
`razer_attr_write_poll_rate`, create the `poll_rate` device file for your model in the probe function
(and remove it in the disconnect function), and add to your daemon class:

```python
POLL_RATES = [125, 250, 500, 1000, 2000, 4000, 8000]
METHODS = RazerHuntsmanV3ProTKL.METHODS + ['get_poll_rate', 'set_poll_rate', 'get_supported_poll_rates']
```

**Verify:** set a rate and read it back. It should return the value you set.

### 8. Surviving updates

Package updates overwrite your patches. On Arch, a pacman hook that re-applies an (idempotent) patch
script **before** the DKMS rebuild hook runs keeps it working:

```ini
# /etc/pacman.d/hooks/60-openrazer-mymodel.hook  (60 sorts before the 70-dkms hooks)
[Trigger]
Operation = Install
Operation = Upgrade
Type = Package
Target = openrazer-driver-dkms
Target = openrazer-daemon

[Action]
Description = Re-applying local OpenRazer patch...
When = PostTransaction
Exec = /usr/local/lib/openrazer-mymodel-patch.py
```

On other distros, re-apply manually after each OpenRazer update and check step 3 again.

### 9. Share it upstream

Once it works, open a pull request at [openrazer/openrazer](https://github.com/openrazer/openrazer) so
everyone gets it and you can drop the local patch.

## Recovery: keyboard stopped working

Use the on-screen keyboard or a second keyboard.

1. Hand the keyboard back to the normal driver (replace `02D0` with your ID):

   ```bash
   for h in /sys/bus/hid/devices/0003:1532:02D0.*; do
     echo -n "$(basename $h)" | sudo tee /sys/bus/hid/drivers/hid-generic/bind
   done
   ```

2. Remove your ID from the udev rule (or reinstall the OpenRazer package) so it doesn't happen again on
   the next replug.
3. Find out why the module didn't have your ID (`modinfo razerkbd | grep -i <id>`), fix it, and start
   again from step 3.
