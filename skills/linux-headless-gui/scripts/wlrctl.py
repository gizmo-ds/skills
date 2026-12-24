#!/usr/bin/env python3
"""Minimal Wayland control helper for headless wlroots compositors.

Uses only the Python 3 standard library to speak Wayland protocols directly over
$XDG_RUNTIME_DIR/$WAYLAND_DISPLAY:
  - zwlr_output_manager_v1          (resize / inspect virtual outputs)
  - zwlr_virtual_pointer_manager_v1 (move, click, rclick, mclick, dblclick, drag, scroll)
  - zwp_virtual_keyboard_manager_v1 (key, type)
"""

from __future__ import annotations

import array
import os
import socket
import struct
import sys
import tempfile
import time

# Linux input event button codes
BTN_LEFT = 0x110
BTN_RIGHT = 0x111
BTN_MIDDLE = 0x112

# XKB modifier bitmasks matching our embedded keymap
MOD_SHIFT = 1 << 0
MOD_CTRL = 1 << 2
MOD_ALT = 1 << 3
MOD_SUPER = 1 << 6

# Standard Linux evdev keycodes (XKB keycode = evdev + 8)
EVDEV_KEYS: dict[str, int] = {
    "Escape": 1,
    "1": 2, "2": 3, "3": 4, "4": 5, "5": 6, "6": 7, "7": 8, "8": 9, "9": 10, "0": 11,
    "minus": 12, "equal": 13, "BackSpace": 14, "Tab": 15,
    "q": 16, "w": 17, "e": 18, "r": 19, "t": 20, "y": 21, "u": 22, "i": 23, "o": 24, "p": 25,
    "bracketleft": 26, "bracketright": 27, "Return": 28,
    "Control_L": 29,
    "a": 30, "s": 31, "d": 32, "f": 33, "g": 34, "h": 35, "j": 36, "k": 37, "l": 38,
    "semicolon": 39, "apostrophe": 40, "grave": 41,
    "Shift_L": 42, "backslash": 43,
    "z": 44, "x": 45, "c": 46, "v": 47, "b": 48, "n": 49, "m": 50,
    "comma": 51, "period": 52, "slash": 53,
    "Shift_R": 54, "Alt_L": 56, "space": 57,
    "F1": 59, "F2": 60, "F3": 61, "F4": 62, "F5": 63, "F6": 64,
    "F7": 65, "F8": 66, "F9": 67, "F10": 68, "F11": 87, "F12": 88,
    "Home": 102, "Up": 103, "Page_Up": 104,
    "Left": 105, "Right": 106,
    "End": 107, "Down": 108, "Page_Down": 109,
    "Insert": 110, "Delete": 111,
    "Super_L": 125,
}

# Friendly aliases (case-insensitive lookup fallback)
KEY_ALIASES: dict[str, str] = {
    "esc": "Escape",
    "enter": "Return",
    "return": "Return",
    "tab": "Tab",
    "backspace": "BackSpace",
    "bs": "BackSpace",
    "space": "space",
    "del": "Delete",
    "delete": "Delete",
    "ins": "Insert",
    "insert": "Insert",
    "home": "Home",
    "end": "End",
    "pgup": "Page_Up",
    "pageup": "Page_Up",
    "page_up": "Page_Up",
    "pgdn": "Page_Down",
    "pagedown": "Page_Down",
    "page_down": "Page_Down",
    "up": "Up",
    "down": "Down",
    "left": "Left",
    "right": "Right",
    "minus": "minus",
    "equal": "equal",
    "plus": "equal",
    "comma": "comma",
    "period": "period",
    "slash": "slash",
    "backslash": "backslash",
    "semicolon": "semicolon",
    "apostrophe": "apostrophe",
    "grave": "grave",
    "bracketleft": "bracketleft",
    "bracketright": "bracketright",
}

# Printable ASCII -> (evdev_key_name, needs_shift)
CHAR_MAP: dict[str, tuple[str, bool]] = {
    " ": ("space", False),
    "\n": ("Return", False),
    "\t": ("Tab", False),
    "-": ("minus", False), "_": ("minus", True),
    "=": ("equal", False), "+": ("equal", True),
    "[": ("bracketleft", False), "{": ("bracketleft", True),
    "]": ("bracketright", False), "}": ("bracketright", True),
    "\\": ("backslash", False), "|": ("backslash", True),
    ";": ("semicolon", False), ":": ("semicolon", True),
    "'": ("apostrophe", False), '"': ("apostrophe", True),
    "`": ("grave", False), "~": ("grave", True),
    ",": ("comma", False), "<": ("comma", True),
    ".": ("period", False), ">": ("period", True),
    "/": ("slash", False), "?": ("slash", True),
    "!": ("1", True), "@": ("2", True), "#": ("3", True), "$": ("4", True),
    "%": ("5", True), "^": ("6", True), "&": ("7", True), "*": ("8", True),
    "(": ("9", True), ")": ("0", True),
}
for _c in "abcdefghijklmnopqrstuvwxyz":
    CHAR_MAP[_c] = (_c, False)
    CHAR_MAP[_c.upper()] = (_c, True)
for _c in "0123456789":
    CHAR_MAP[_c] = (_c, False)

# Self-contained US QWERTY XKB keymap (no external xkbcommon dependency)
US_XKB_KEYMAP = """\
xkb_keymap {
  xkb_keycodes "evdev" {
    minimum = 8;
    maximum = 255;
    <ESC>  = 9;
    <AE01> = 10; <AE02> = 11; <AE03> = 12; <AE04> = 13; <AE05> = 14;
    <AE06> = 15; <AE07> = 16; <AE08> = 17; <AE09> = 18; <AE10> = 19;
    <AE11> = 20; <AE12> = 21; <BKSP> = 22; <TAB>  = 23;
    <AD01> = 24; <AD02> = 25; <AD03> = 26; <AD04> = 27; <AD05> = 28;
    <AD06> = 29; <AD07> = 30; <AD08> = 31; <AD09> = 32; <AD10> = 33;
    <AD11> = 34; <AD12> = 35; <RTRN> = 36; <LCTL> = 37;
    <AC01> = 38; <AC02> = 39; <AC03> = 40; <AC04> = 41; <AC05> = 42;
    <AC06> = 43; <AC07> = 44; <AC08> = 45; <AC09> = 46; <AC10> = 47;
    <AC11> = 48; <TLDE> = 49; <LFSH> = 50; <BKSL> = 51;
    <AB01> = 52; <AB02> = 53; <AB03> = 54; <AB04> = 55; <AB05> = 56;
    <AB06> = 57; <AB07> = 58; <AB08> = 59; <AB09> = 60; <AB10> = 61;
    <RTSH> = 62; <LALT> = 64; <SPCE> = 65;
    <FK01> = 67; <FK02> = 68; <FK03> = 69; <FK04> = 70; <FK05> = 71;
    <FK06> = 72; <FK07> = 73; <FK08> = 74; <FK09> = 75; <FK10> = 76;
    <FK11> = 95; <FK12> = 96;
    <HOME> = 110; <UP>   = 111; <PGUP> = 112;
    <LEFT> = 113; <RGHT> = 114;
    <END>  = 115; <DOWN> = 116; <PGDN> = 117;
    <INS>  = 118; <DELE> = 119;
    <LWIN> = 133;
  };
  xkb_types "minimal" {
    virtual_modifiers Alt, Super;
    type "ONE_LEVEL" {
      modifiers = none;
      level_name[Level1] = "Any";
    };
    type "TWO_LEVEL" {
      modifiers = Shift;
      map[Shift] = Level2;
      level_name[Level1] = "Base";
      level_name[Level2] = "Shift";
    };
    type "ALPHABETIC" {
      modifiers = Shift;
      map[Shift] = Level2;
      level_name[Level1] = "Base";
      level_name[Level2] = "Shift";
    };
  };
  xkb_compatibility "minimal" {
    interpret Any+AnyOf(all) { action = SetMods(modifiers=modMapMods,clearLocks); };
  };
  xkb_symbols "us" {
    key <ESC>  { [ Escape ] };
    key <AE01> { [ 1, exclam ] };
    key <AE02> { [ 2, at ] };
    key <AE03> { [ 3, numbersign ] };
    key <AE04> { [ 4, dollar ] };
    key <AE05> { [ 5, percent ] };
    key <AE06> { [ 6, asciicircum ] };
    key <AE07> { [ 7, ampersand ] };
    key <AE08> { [ 8, asterisk ] };
    key <AE09> { [ 9, parenleft ] };
    key <AE10> { [ 0, parenright ] };
    key <AE11> { [ minus, underscore ] };
    key <AE12> { [ equal, plus ] };
    key <BKSP> { [ BackSpace ] };
    key <TAB>  { [ Tab, ISO_Left_Tab ] };
    key <AD01> { [ q, Q ] }; key <AD02> { [ w, W ] }; key <AD03> { [ e, E ] };
    key <AD04> { [ r, R ] }; key <AD05> { [ t, T ] }; key <AD06> { [ y, Y ] };
    key <AD07> { [ u, U ] }; key <AD08> { [ i, I ] }; key <AD09> { [ o, O ] };
    key <AD10> { [ p, P ] };
    key <AD11> { [ bracketleft, braceleft ] };
    key <AD12> { [ bracketright, braceright ] };
    key <RTRN> { [ Return ] };
    key <LCTL> { [ Control_L ] };
    key <AC01> { [ a, A ] }; key <AC02> { [ s, S ] }; key <AC03> { [ d, D ] };
    key <AC04> { [ f, F ] }; key <AC05> { [ g, G ] }; key <AC06> { [ h, H ] };
    key <AC07> { [ j, J ] }; key <AC08> { [ k, K ] }; key <AC09> { [ l, L ] };
    key <AC10> { [ semicolon, colon ] };
    key <AC11> { [ apostrophe, quotedbl ] };
    key <TLDE> { [ grave, asciitilde ] };
    key <LFSH> { [ Shift_L ] };
    key <BKSL> { [ backslash, bar ] };
    key <AB01> { [ z, Z ] }; key <AB02> { [ x, X ] }; key <AB03> { [ c, C ] };
    key <AB04> { [ v, V ] }; key <AB05> { [ b, B ] }; key <AB06> { [ n, N ] };
    key <AB07> { [ m, M ] };
    key <AB08> { [ comma, less ] };
    key <AB09> { [ period, greater ] };
    key <AB10> { [ slash, question ] };
    key <RTSH> { [ Shift_R ] };
    key <LALT> { [ Alt_L ] };
    key <SPCE> { [ space ] };
    key <FK01> { [ F1 ] };  key <FK02> { [ F2 ] };  key <FK03> { [ F3 ] };
    key <FK04> { [ F4 ] };  key <FK05> { [ F5 ] };  key <FK06> { [ F6 ] };
    key <FK07> { [ F7 ] };  key <FK08> { [ F8 ] };  key <FK09> { [ F9 ] };
    key <FK10> { [ F10 ] }; key <FK11> { [ F11 ] }; key <FK12> { [ F12 ] };
    key <HOME> { [ Home ] };  key <UP>   { [ Up ] };    key <PGUP> { [ Prior ] };
    key <LEFT> { [ Left ] };  key <RGHT> { [ Right ] };
    key <END>  { [ End ] };   key <DOWN> { [ Down ] };  key <PGDN> { [ Next ] };
    key <INS>  { [ Insert ] }; key <DELE> { [ Delete ] };
    key <LWIN> { [ Super_L ] };
    modifier_map Shift   { <LFSH>, <RTSH> };
    modifier_map Control { <LCTL> };
    modifier_map Mod1    { <LALT> };
    modifier_map Mod4    { <LWIN> };
  };
};
"""


def wl_pack_str(text: str) -> bytes:
    raw = text.encode("utf-8") + b"\x00"
    pad = (4 - (len(raw) % 4)) % 4
    return struct.pack("=I", len(raw)) + raw + (b"\x00" * pad)


def wl_unpack_str(payload: bytes, offset: int = 0) -> tuple[str, int]:
    (length,) = struct.unpack_from("=I", payload, offset)
    raw = payload[offset + 4 : offset + 4 + max(length - 1, 0)]
    padded = (length + 3) & ~3
    return raw.decode("utf-8", "replace"), offset + 4 + padded


def wl_fixed(value: float) -> int:
    return int(round(value * 256.0))


class WaylandClient:
    def __init__(self) -> None:
        disp = os.environ.get("WAYLAND_DISPLAY")
        if not disp:
            raise RuntimeError("WAYLAND_DISPLAY is not set")
        if os.path.isabs(disp):
            sock_path = disp
        else:
            runtime_dir = os.environ.get("XDG_RUNTIME_DIR")
            if not runtime_dir:
                raise RuntimeError("XDG_RUNTIME_DIR is not set")
            sock_path = os.path.join(runtime_dir, disp)
        if not os.path.exists(sock_path):
            raise RuntimeError(f"Wayland socket not found: {sock_path}")

        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(5.0)
        self.sock.connect(sock_path)
        self._buf = b""
        self._next_id = 2
        self.globals: dict[str, list[tuple[int, int]]] = {}
        self.registry_id = self.alloc_id()
        self.send(1, 1, struct.pack("=I", self.registry_id))
        self.roundtrip()

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass

    def alloc_id(self) -> int:
        oid = self._next_id
        self._next_id += 1
        return oid

    def send(self, oid: int, opcode: int, payload: bytes = b"", fds: list[int] | None = None) -> None:
        msg = struct.pack("=IHH", oid, opcode, 8 + len(payload)) + payload
        if fds:
            anc = [(socket.SOL_SOCKET, socket.SCM_RIGHTS, array.array("i", fds))]
            self.sock.sendmsg([msg], anc)
        else:
            self.sock.sendall(msg)

    def bind(self, iface: str, max_ver: int, index: int = 0) -> tuple[int, int]:
        entries = self.globals.get(iface)
        if not entries or index >= len(entries):
            raise RuntimeError(f"Compositor does not advertise required protocol: {iface}")
        name, avail_ver = entries[index]
        ver = min(avail_ver, max_ver)
        oid = self.alloc_id()
        payload = struct.pack("=I", name) + wl_pack_str(iface) + struct.pack("=II", ver, oid)
        self.send(self.registry_id, 0, payload)
        return oid, ver

    def recv_event(self) -> tuple[int, int, bytes]:
        while True:
            if len(self._buf) >= 8:
                oid, opcode, size = struct.unpack_from("=IHH", self._buf, 0)
                if len(self._buf) >= size:
                    payload = self._buf[8:size]
                    self._buf = self._buf[size:]
                    if oid == 1 and opcode == 0:
                        err_oid, err_code = struct.unpack_from("=II", payload, 0)
                        err_msg, _ = wl_unpack_str(payload, 8)
                        raise RuntimeError(
                            f"Wayland protocol error on object {err_oid} (code {err_code}): {err_msg}"
                        )
                    if oid == self.registry_id and opcode == 0:
                        name, = struct.unpack_from("=I", payload, 0)
                        iface, off = wl_unpack_str(payload, 4)
                        (ver,) = struct.unpack_from("=I", payload, off)
                        self.globals.setdefault(iface, []).append((name, ver))
                    return oid, opcode, payload
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError("Wayland compositor closed the connection")
            self._buf += chunk

    def roundtrip(self, handler=None) -> None:
        cb_id = self.alloc_id()
        self.send(1, 0, struct.pack("=I", cb_id))
        while True:
            oid, opcode, payload = self.recv_event()
            if oid == cb_id and opcode == 0:
                return
            if handler is not None:
                handler(oid, opcode, payload)

    def get_outputs(self) -> list[dict]:
        outputs: dict[int, dict] = {}
        count = len(self.globals.get("wl_output", []))
        for i in range(count):
            oid, _ = self.bind("wl_output", 4, index=i)
            outputs[oid] = {"id": oid, "name": f"output-{i}", "width": 0, "height": 0, "refresh": 0, "scale": 1}

        def on_event(oid: int, opcode: int, payload: bytes) -> None:
            out = outputs.get(oid)
            if not out:
                return
            if opcode == 1:  # mode
                flags, w, h, refresh = struct.unpack_from("=Iiii", payload, 0)
                if flags & 1:
                    out["width"], out["height"], out["refresh"] = w, h, refresh
            elif opcode == 3:  # scale
                (out["scale"],) = struct.unpack_from("=i", payload, 0)
            elif opcode == 4:  # name (v4)
                out["name"], _ = wl_unpack_str(payload, 0)

        self.roundtrip(on_event)
        return list(outputs.values())


def cmd_info(wl: WaylandClient) -> int:
    outputs = wl.get_outputs()
    print("outputs:")
    for o in outputs:
        hz = o["refresh"] / 1000.0 if o["refresh"] else 0.0
        print(f"  {o['name']}: {o['width']}x{o['height']}@{hz:.1f}Hz (scale {o['scale']})")
    wanted = [
        "zwlr_screencopy_manager_v1",
        "ext_image_copy_capture_manager_v1",
        "zwlr_virtual_pointer_manager_v1",
        "zwp_virtual_keyboard_manager_v1",
        "zwlr_output_manager_v1",
        "zwlr_data_control_manager_v1",
    ]
    print("protocols:")
    for iface in wanted:
        entries = wl.globals.get(iface)
        status = f"v{entries[0][1]}" if entries else "missing"
        print(f"  {iface}: {status}")
    return 0


def cmd_resize(wl: WaylandClient, width: int, height: int, refresh_hz: int = 60, target_name: str | None = None) -> int:
    mgr_id, _ = wl.bind("zwlr_output_manager_v1", 4)
    heads: dict[int, dict] = {}
    serial_holder = {"serial": None}

    def on_mgr_event(oid: int, opcode: int, payload: bytes) -> None:
        if oid == mgr_id:
            if opcode == 0:  # head(new_id)
                (head_id,) = struct.unpack_from("=I", payload, 0)
                heads[head_id] = {"id": head_id, "name": "", "enabled": 1, "x": 0, "y": 0}
            elif opcode == 1:  # done(serial)
                (serial_holder["serial"],) = struct.unpack_from("=I", payload, 0)
        elif oid in heads:
            h = heads[oid]
            if opcode == 0:  # name
                h["name"], _ = wl_unpack_str(payload, 0)
            elif opcode == 4:  # enabled
                (h["enabled"],) = struct.unpack_from("=i", payload, 0)
            elif opcode == 6:  # position
                h["x"], h["y"] = struct.unpack_from("=ii", payload, 0)

    while serial_holder["serial"] is None:
        oid, opcode, payload = wl.recv_event()
        on_mgr_event(oid, opcode, payload)

    if not heads:
        raise RuntimeError("No outputs reported by zwlr_output_manager_v1")

    chosen = None
    for h in heads.values():
        if target_name is None or h["name"] == target_name:
            chosen = h
            break
    if chosen is None:
        names = ", ".join(h["name"] for h in heads.values())
        raise RuntimeError(f"Output '{target_name}' not found (available: {names})")

    cfg_id = wl.alloc_id()
    wl.send(mgr_id, 0, struct.pack("=II", cfg_id, serial_holder["serial"]))
    for h in heads.values():
        if h["id"] == chosen["id"]:
            cfg_head_id = wl.alloc_id()
            wl.send(cfg_id, 0, struct.pack("=II", cfg_head_id, h["id"]))
            # set_custom_mode(width, height, refresh_mHz) opcode=1
            wl.send(cfg_head_id, 1, struct.pack("=iii", width, height, refresh_hz * 1000))
        elif h["enabled"]:
            cfg_head_id = wl.alloc_id()
            wl.send(cfg_id, 0, struct.pack("=II", cfg_head_id, h["id"]))
        else:
            wl.send(cfg_id, 1, struct.pack("=I", h["id"]))

    # apply() opcode=2
    wl.send(cfg_id, 2)
    while True:
        oid, opcode, _ = wl.recv_event()
        if oid == cfg_id:
            if opcode == 0:  # succeeded
                wl.send(cfg_id, 4)  # destroy
                wl.send(mgr_id, 1)  # stop
                wl.roundtrip()
                print(f"Resized {chosen['name']} to {width}x{height}@{refresh_hz}Hz")
                return 0
            if opcode == 1:  # failed
                raise RuntimeError(f"Compositor rejected mode {width}x{height}@{refresh_hz}Hz")
            if opcode == 2:  # cancelled
                raise RuntimeError("Output configuration was cancelled by compositor")


class VirtualPointer:
    def __init__(self, wl: WaylandClient) -> None:
        self.wl = wl
        outputs = wl.get_outputs()
        if not outputs or outputs[0]["width"] <= 0 or outputs[0]["height"] <= 0:
            raise RuntimeError("Could not determine virtual output dimensions")
        self.width = outputs[0]["width"]
        self.height = outputs[0]["height"]
        mgr_id, _ = wl.bind("zwlr_virtual_pointer_manager_v1", 2)
        self.ptr_id = wl.alloc_id()
        # create_virtual_pointer(seat=0, id=ptr_id) opcode=0
        wl.send(mgr_id, 0, struct.pack("=II", 0, self.ptr_id))
        wl.roundtrip()
        self._t0 = time.monotonic()

    def _ts(self) -> int:
        return int((time.monotonic() - self._t0) * 1000) & 0xFFFFFFFF

    def move(self, x: int, y: int) -> None:
        cx = max(0, min(x, self.width - 1))
        cy = max(0, min(y, self.height - 1))
        self.wl.send(self.ptr_id, 1, struct.pack("=IIIII", self._ts(), cx, cy, self.width, self.height))
        self.wl.send(self.ptr_id, 4)  # frame
        self.wl.roundtrip()

    def button(self, code: int, pressed: bool) -> None:
        self.wl.send(self.ptr_id, 2, struct.pack("=III", self._ts(), code, 1 if pressed else 0))
        self.wl.send(self.ptr_id, 4)  # frame
        self.wl.roundtrip()

    def click(self, x: int, y: int, code: int = BTN_LEFT, count: int = 1) -> None:
        self.move(x, y)
        time.sleep(0.06)
        for i in range(count):
            self.button(code, True)
            time.sleep(0.05)
            self.button(code, False)
            if i + 1 < count:
                time.sleep(0.08)

    def drag(self, x1: int, y1: int, x2: int, y2: int, steps: int = 12) -> None:
        self.move(x1, y1)
        time.sleep(0.06)
        self.button(BTN_LEFT, True)
        time.sleep(0.05)
        for i in range(1, steps + 1):
            nx = round(x1 + (x2 - x1) * i / steps)
            ny = round(y1 + (y2 - y1) * i / steps)
            self.move(nx, ny)
            time.sleep(0.02)
        self.button(BTN_LEFT, False)

    def scroll(self, direction: str, count: int = 1) -> None:
        if direction == "up":
            axis, step = 0, -1
        elif direction == "down":
            axis, step = 0, 1
        elif direction == "left":
            axis, step = 1, -1
        elif direction == "right":
            axis, step = 1, 1
        else:
            raise ValueError("scroll direction must be up, down, left, or right")
        for _ in range(max(1, count)):
            self.wl.send(self.ptr_id, 5, struct.pack("=I", 0))  # axis_source(wheel)
            # axis_discrete(time, axis, value: fixed, discrete: int) opcode=7
            self.wl.send(self.ptr_id, 7, struct.pack("=IIii", self._ts(), axis, wl_fixed(step * 15.0), step))
            self.wl.send(self.ptr_id, 4)  # frame
            self.wl.roundtrip()
            time.sleep(0.04)

    def destroy(self) -> None:
        self.wl.send(self.ptr_id, 8)
        self.wl.roundtrip()


class VirtualKeyboard:
    def __init__(self, wl: WaylandClient) -> None:
        self.wl = wl
        seat_id, _ = wl.bind("wl_seat", 7)
        mgr_id, _ = wl.bind("zwp_virtual_keyboard_manager_v1", 1)
        self.kbd_id = wl.alloc_id()
        # create_virtual_keyboard(seat, id) opcode=0
        wl.send(mgr_id, 0, struct.pack("=II", seat_id, self.kbd_id))

        keymap_bytes = US_XKB_KEYMAP.encode("utf-8") + b"\x00"
        with tempfile.TemporaryFile() as tmp:
            tmp.write(keymap_bytes)
            tmp.flush()
            tmp.seek(0)
            # keymap(format=1 [XKB_V1], fd, size) opcode=0
            wl.send(self.kbd_id, 0, struct.pack("=II", 1, len(keymap_bytes)), fds=[tmp.fileno()])
        wl.roundtrip()
        self._t0 = time.monotonic()

    def _ts(self) -> int:
        return int((time.monotonic() - self._t0) * 1000) & 0xFFFFFFFF

    def _set_mods(self, depressed: int) -> None:
        self.wl.send(self.kbd_id, 2, struct.pack("=IIII", depressed, 0, 0, 0))

    def _key_event(self, evdev_code: int, pressed: bool) -> None:
        self.wl.send(self.kbd_id, 1, struct.pack("=III", self._ts(), evdev_code, 1 if pressed else 0))

    def press(self, key_name: str, mods: int = 0) -> None:
        evdev_code = EVDEV_KEYS.get(key_name)
        if evdev_code is None:
            raise ValueError(f"Unknown key name: {key_name}")
        if mods:
            self._set_mods(mods)
        self._key_event(evdev_code, True)
        self.wl.roundtrip()
        time.sleep(0.025)
        self._key_event(evdev_code, False)
        if mods:
            self._set_mods(0)
        self.wl.roundtrip()
        time.sleep(0.025)

    def send_spec(self, spec: str) -> None:
        mods = 0
        rest = spec
        while "+" in rest:
            prefix, tail = rest.split("+", 1)
            low = prefix.lower()
            if low in ("ctrl", "control"):
                mods |= MOD_CTRL
            elif low == "shift":
                mods |= MOD_SHIFT
            elif low == "alt":
                mods |= MOD_ALT
            elif low in ("super", "meta", "win"):
                mods |= MOD_SUPER
            else:
                break
            rest = tail

        if rest in EVDEV_KEYS:
            key_name = rest
        elif rest.lower() in KEY_ALIASES:
            key_name = KEY_ALIASES[rest.lower()]
        elif len(rest) == 1 and rest in CHAR_MAP:
            key_name, need_shift = CHAR_MAP[rest]
            if need_shift:
                mods |= MOD_SHIFT
        elif rest.upper() in EVDEV_KEYS:  # F1..F12
            key_name = rest.upper()
        else:
            raise ValueError(f"Unknown key spec: '{spec}'")

        self.press(key_name, mods)

    def type_text(self, text: str) -> None:
        for ch in text:
            entry = CHAR_MAP.get(ch)
            if entry is None:
                raise ValueError(f"Unsupported non-ASCII/control character: {ch!r}")
            key_name, need_shift = entry
            self.press(key_name, MOD_SHIFT if need_shift else 0)

    def destroy(self) -> None:
        self.wl.send(self.kbd_id, 3)
        self.wl.roundtrip()


def usage() -> None:
    sys.stderr.write(
        "usage:\n"
        "  wlrctl.py info\n"
        "  wlrctl.py resize W H [REFRESH_HZ] [OUTPUT_NAME]\n"
        "  wlrctl.py move X Y\n"
        "  wlrctl.py click X Y\n"
        "  wlrctl.py rclick X Y\n"
        "  wlrctl.py mclick X Y\n"
        "  wlrctl.py dblclick X Y\n"
        "  wlrctl.py drag X1 Y1 X2 Y2\n"
        "  wlrctl.py scroll up|down|left|right [N]\n"
        "  wlrctl.py key [Ctrl+|Alt+|Shift+|Super+]KEY\n"
        "  wlrctl.py type TEXT\n"
    )


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        usage()
        return 2

    cmd = argv[1]
    wl = WaylandClient()
    try:
        if cmd == "info" and len(argv) == 2:
            return cmd_info(wl)
        if cmd == "resize" and len(argv) in (4, 5, 6):
            w, h = int(argv[2]), int(argv[3])
            hz = int(argv[4]) if len(argv) >= 5 else 60
            out = argv[5] if len(argv) == 6 else None
            return cmd_resize(wl, w, h, hz, out)
        if cmd in ("move", "click", "rclick", "mclick", "dblclick") and len(argv) == 4:
            x, y = int(argv[2]), int(argv[3])
            ptr = VirtualPointer(wl)
            try:
                if cmd == "move":
                    ptr.move(x, y)
                elif cmd == "click":
                    ptr.click(x, y, BTN_LEFT, 1)
                elif cmd == "rclick":
                    ptr.click(x, y, BTN_RIGHT, 1)
                elif cmd == "mclick":
                    ptr.click(x, y, BTN_MIDDLE, 1)
                elif cmd == "dblclick":
                    ptr.click(x, y, BTN_LEFT, 2)
            finally:
                ptr.destroy()
            return 0
        if cmd == "drag" and len(argv) == 6:
            ptr = VirtualPointer(wl)
            try:
                ptr.drag(int(argv[2]), int(argv[3]), int(argv[4]), int(argv[5]))
            finally:
                ptr.destroy()
            return 0
        if cmd == "scroll" and len(argv) in (3, 4):
            count = int(argv[3]) if len(argv) == 4 else 1
            ptr = VirtualPointer(wl)
            try:
                ptr.scroll(argv[2], count)
            finally:
                ptr.destroy()
            return 0
        if cmd == "key" and len(argv) == 3:
            kbd = VirtualKeyboard(wl)
            try:
                kbd.send_spec(argv[2])
            finally:
                kbd.destroy()
            return 0
        if cmd == "type" and len(argv) == 3:
            kbd = VirtualKeyboard(wl)
            try:
                kbd.type_text(argv[2])
            finally:
                kbd.destroy()
            return 0

        usage()
        return 2
    finally:
        wl.close()


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except Exception as exc:
        sys.stderr.write(f"wlrctl: {exc}\n")
        sys.exit(1)
