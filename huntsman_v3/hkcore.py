"""Razer Huntsman V3 Pro family control over Linux hidraw. Unofficial; not affiliated with Razer.

Protocol facts from community reverse engineering (huntsman-for-mac, easyrazer, kouok415/razer_driver).
Each model in MODELS is either tested (reads and RAM writes allowed) or untested (read-only: only the
probe works). See docs/ADDING_A_MODEL.md.

SAFETY: only an allowlist of commands can be sent. Writes are only ever sent with profile 0
(the keyboard's RAM working copy); onboard flash profiles (1-5) are never written. A replug restores flash.
"""
import fcntl, glob, os, time

VID = 0x1532
# pid: (name, tested). Untested models are read-only until someone confirms them with probe.sh.
MODELS = {
    0x02D0: ("Huntsman V3 Pro TKL 8KHz", True),
    0x02A6: ("Huntsman V3 Pro", False),
    0x02A7: ("Huntsman V3 Pro TKL", False),
    0x02B0: ("Huntsman V3 Pro Mini", False),
    0x02CF: ("Huntsman V3 Pro 8KHz", False),
}
TID = 0x1F
LIVE = 0
STATUS_NEW, STATUS_BUSY, STATUS_OK, STATUS_FAIL, STATUS_TIMEOUT, STATUS_UNSUPPORTED = 0, 1, 2, 3, 4, 5
FULL_MM = 255 * 256 / 16380          # threshold 255 -> 3.985 mm
RT_UNITS_PER_MM = 16380.0
RELEASE_GAP = 6
MIN_THR, MAX_THR = 7, 255

READ_CMDS = {(0x00, 0x81), (0x05, 0x84), (0x02, 0x92)}
WRITE_CMDS = {(0x02, 0x12), (0x02, 0x1A), (0x02, 0x20), (0x02, 0x21)}   # all must carry profile 0

KEYS = {"`": 1, "1": 2, "2": 3, "3": 4, "4": 5, "5": 6, "6": 7, "7": 8, "8": 9, "9": 10, "0": 11, "-": 12,
        "=": 13, "Backspace": 15, "Tab": 16, "Q": 17, "W": 18, "E": 19, "R": 20, "T": 21, "Y": 22, "U": 23,
        "I": 24, "O": 25, "P": 26, "[": 27, "]": 28, "\\": 29, "Caps": 30, "A": 31, "S": 32, "D": 33, "F": 34,
        "G": 35, "H": 36, "J": 37, "K": 38, "L": 39, ";": 40, "'": 41, "Enter": 43, "LShift": 44, "Z": 46,
        "X": 47, "C": 48, "V": 49, "B": 50, "N": 51, "M": 52, ",": 53, ".": 54, "/": 55, "RShift": 57,
        "LCtrl": 58, "LAlt": 60, "Space": 61, "RAlt": 62, "RCtrl": 64, "Ins": 75, "Del": 76, "Left": 79,
        "Home": 80, "End": 81, "Up": 83, "Down": 84, "PgUp": 85, "PgDn": 86, "Right": 89, "Esc": 110,
        "F1": 112, "F2": 113, "F3": 114, "F4": 115, "F5": 116, "F6": 117, "F7": 118, "F8": 119, "F9": 120,
        "F10": 121, "F11": 122, "F12": 123, "PrtSc": 124, "ScrLk": 125, "Pause": 126, "LWin": 127, "Menu": 129}
KEY_NAMES = {v: k for k, v in KEYS.items()}
# Firmware keeps these at a fixed 2.0 mm and ignores writes (seen on 02D0, fw 1.04)
FIXED_KEYS = {KEYS[n] for n in ("Ins", "Del", "Home", "End", "PgUp", "PgDn")}


class DeviceError(Exception):
    pass


def _IOC(d, t, nr, size):
    return (d << 30) | (size << 16) | (t << 8) | nr

def HIDIOCSFEATURE(n): return _IOC(3, ord("H"), 0x06, n)
def HIDIOCGFEATURE(n): return _IOC(3, ord("H"), 0x07, n)


def crc(r):
    c = 0
    for b in r[2:88]:
        c ^= b
    return c


def build(cls, cid, args=(), size=None):
    args = bytes(args)
    if len(args) > 80:
        raise ValueError("args too long")
    r = bytearray(90)
    r[1] = TID
    r[5] = len(args) if size is None else size
    r[6], r[7] = cls, cid
    r[8:8 + len(args)] = args
    r[88] = crc(r)
    return r


def thr_to_mm(t):
    return round(t * FULL_MM / 255, 2)

def mm_to_thr(mm):
    if mm == 1.2:
        return 76                      # Synapse factory value
    return max(MIN_THR, min(MAX_THR, round(mm / FULL_MM * 255)))

def rt_bytes(mm):
    if not 0.1 <= mm <= 2.5:
        raise ValueError("Rapid Trigger distance must be 0.1-2.5 mm")
    return max(1, min(0xFFFF, round(mm * RT_UNITS_PER_MM))).to_bytes(2, "big")


def find_hidraw(interface=3):
    """(hidraw node, pid) of the control interface of the first known model connected."""
    for node in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        path = os.path.realpath(os.path.join(node, "device"))
        for pid in MODELS:
            if f":{VID:04X}:{pid:04X}." in path and f":1.{interface}/" in path:
                return "/dev/" + os.path.basename(node), pid
    return None, None


class Keyboard:
    def __init__(self, interface=3):
        dev, pid = find_hidraw(interface)
        if not dev:
            raise DeviceError("No supported Huntsman V3 Pro keyboard found")
        self.pid = pid
        self.name, self.tested = MODELS[pid]
        try:
            self.fd = os.open(dev, os.O_RDWR)
        except PermissionError:
            raise DeviceError(f"No permission for {dev} (udev rule missing?)")
        self.dev = dev

    def close(self):
        os.close(self.fd)

    def _exchange(self, req):
        buf = bytearray(b"\x00" + req)
        fcntl.ioctl(self.fd, HIDIOCSFEATURE(91), buf)
        for _ in range(200):
            time.sleep(0.002)
            r = bytearray(91)
            fcntl.ioctl(self.fd, HIDIOCGFEATURE(91), r)
            resp = bytes(r[1:])
            if resp[0] not in (STATUS_NEW, STATUS_BUSY):
                return resp
        return resp

    def cmd(self, cls, cid, args=(), size=None):
        if (cls, cid) in WRITE_CMDS:
            if not self.tested:
                raise DeviceError(f"refusing: the {self.name} is untested, so it is read-only "
                                  "(see docs/ADDING_A_MODEL.md)")
            args = bytes(args)
            pidx = 1 if (cls, cid) == (0x02, 0x1A) else 0      # 02:1A = [0, profile, entries...]
            if len(args) <= pidx or args[pidx] != LIVE or (pidx == 1 and args[0] != 0):
                raise DeviceError("refusing: writes go to RAM profile 0 only")
        elif (cls, cid) not in READ_CMDS:
            raise DeviceError(f"refusing: command {cls:02X}:{cid:02X} not on allowlist")
        req = build(cls, cid, args, size)
        resp = self._exchange(req)
        if resp[6] != cls or resp[7] != cid:
            raise DeviceError(f"reply mismatch for {cls:02X}:{cid:02X}")
        if resp[88] != crc(resp):
            raise DeviceError(f"bad checksum on {cls:02X}:{cid:02X}")
        if resp[0] != STATUS_OK:
            what = {STATUS_UNSUPPORTED: "not supported", STATUS_FAIL: "failed", STATUS_TIMEOUT: "timed out"}
            raise DeviceError(f"{cls:02X}:{cid:02X} {what.get(resp[0], 'status %02X' % resp[0])}")
        return resp[8:88]

    # ---- reads ----
    def firmware(self):
        a = self.cmd(0x00, 0x81, size=2)
        return f"{a[0]}.{a[1]:02d}"

    def active_profile(self):
        return self.cmd(0x05, 0x84, size=1)[0]

    def read_key(self, key, profile=LIVE):
        d = self.cmd(0x02, 0x92, [profile, key, 0], 80)
        n = d[6]
        if d[0] != profile or d[1] != key or d[2] != 0 or 7 + n > 80:
            raise DeviceError(f"unexpected key data for key {key}: {bytes(d[:12]).hex()}")
        return bytearray(d[:7 + n])

    def read_points(self, key, profile=LIVE):
        a = self.read_key(key, profile)
        return thr_to_mm(a[3]), thr_to_mm(a[4])

    # ---- RAM-only writes ----
    def set_actuation(self, keys, mm):
        thr = mm_to_thr(mm)
        rel = max(1, thr - RELEASE_GAP)
        failed = []
        for k in keys:
            a = self.read_key(k, LIVE)
            a[3], a[4] = thr, rel
            self.cmd(0x02, 0x12, a, 80)
            if tuple(self.read_key(k, LIVE)[3:5]) != (thr, rel):
                failed.append(k)
        return failed

    def set_rapid(self, keys, press_mm, release_mm, on=True):
        """keys: list of key ids. on=False disables RT for them (RAM)."""
        entries = [bytes([0xFF, 1 if on else 0, 0, 0, 0, 0])]
        for k in keys:
            if on:
                entries.append(bytes([k, 1]) + rt_bytes(release_mm) + rt_bytes(press_mm))
            else:
                entries.append(bytes([k, 0, 0, 0, 0, 0]))
        per = (80 - 2) // 6
        for i in range(0, len(entries), per):
            self.cmd(0x02, 0x1A, bytes([LIVE, LIVE]) + b"".join(entries[i:i + per]))

    def set_rapid_map(self, enabled, keymap):
        """keymap: {key_id: (press_mm, release_mm) or None}. One RAM batch; None disables that key."""
        entries = [bytes([0xFF, 1 if enabled and any(keymap.values()) else 0, 0, 0, 0, 0])]
        for k, rt in keymap.items():
            if enabled and rt:
                entries.append(bytes([k, 1]) + rt_bytes(rt[1]) + rt_bytes(rt[0]))
            else:
                entries.append(bytes([k, 0, 0, 0, 0, 0]))
        per = (80 - 2) // 6
        for i in range(0, len(entries), per):
            self.cmd(0x02, 0x1A, bytes([0, LIVE]) + b"".join(entries[i:i + per]))

    def set_continuous(self, on):
        self.cmd(0x02, 0x20, [LIVE, 1 if on else 0])

    def set_snap_tap(self, pair):
        a, b = pair if pair else (0, 0)
        self.cmd(0x02, 0x21, [LIVE, 1 if pair else 0, a, b])
