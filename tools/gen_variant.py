#!/usr/bin/env python3
"""Make a keyboard variant's folder from a stock firmware image. Writes source only.

  python3 tools/gen_variant.py VARIANT STOCK        STOCK: a dump (.bin) or Lofree's .hex
  python3 tools/gen_variant.py --tables STOCK       only print what the image holds

It reads from the image: the USB product ID, the matrix pins and the default
keymap (6 layers), and writes vial/keyboards/lofree/flow2/VARIANT/ with
keyboard.json, config.h and the default and vial keymaps. What it cannot read is
in SPECS below: where each key sits on the board and how wide it is. That part
only draws the picture in Vial; the matrix positions come from the image.

Stock's own keycodes (0x7E00 and up) are translated with V14_KEYS, valid for
Lofree's "v14" images (USB device version 0.14). A code that isn't known becomes
XXXXXXX and is listed at the end: decide what to do with it by hand.

An existing variant folder is not overwritten unless you pass --force: its
keymap may have been edited, and its Vial UID must not change.
"""
import json
import re
import secrets
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SRC = HERE / "vial" / "keyboards" / "lofree" / "flow2"
LAYERS = 6
WIN_LAYER = 2

# ---------------------------------------------------------------- physical layouts
# One list per row, left to right. (row, col) or (row, col, width) or
# (row, col, width, height). The widths are the usual ones for these layouts;
# they have not been measured on a board.
def run(row, first, last):
    return [(row, c) for c in range(first, last + 1)]

BOTTOM = lambda r: [(r, 0, 1.25), (r, 1, 1.25), (r, 2, 1.25), (r, 6, 5.5), (r, 9, 1.25), (r, 10, 1.25), (r, 11, 1.25)]
SPECS = {
    "win_100": dict(name="Flow2 100 Win Vial", rows=[
        run(0, 0, 12) + [(3, 12)] + run(0, 13, 17),            # Print Screen is matrix (3,12)
        run(1, 0, 12) + [(1, 13, 2)] + run(1, 14, 17),
        [(2, 0, 1.5)] + run(2, 1, 12) + [(2, 13, 1.5)] + run(2, 14, 16) + [(2, 17, 1, 2)],
        [(3, 0, 1.75)] + run(3, 1, 11) + [(3, 13, 2.25)] + run(3, 14, 16),
        [(4, 0, 2.25)] + run(4, 2, 11) + [(4, 12, 1.75)] + run(4, 13, 16) + [(4, 17, 1, 2)],
        BOTTOM(5) + run(5, 12, 16),
    ]),
    "win_84": dict(name="Flow2 84 Win Vial", rows=[
        run(0, 0, 12) + [(3, 12)] + run(0, 13, 14),
        run(1, 0, 12) + [(1, 13, 2), (1, 14)],
        [(2, 0, 1.5)] + run(2, 1, 12) + [(2, 13, 1.5), (2, 14)],
        [(3, 0, 1.75)] + run(3, 1, 11) + [(3, 13, 2.25), (3, 14)],
        [(4, 0, 2.25)] + run(4, 2, 11) + [(4, 12, 1.75), (4, 13), (4, 14)],
        BOTTOM(5) + run(5, 12, 14),
    ]),
    "win_68": dict(name="Flow2 68 Win Vial", rows=[
        run(0, 0, 12) + [(0, 13, 2), (0, 14)],
        [(1, 0, 1.5)] + run(1, 1, 12) + [(1, 13, 1.5), (1, 14)],
        [(2, 0, 1.75)] + run(2, 1, 11) + [(2, 13, 2.25), (2, 14)],
        [(3, 0, 2.25)] + run(3, 2, 11) + [(3, 12, 1.75), (3, 13), (3, 14)],
        BOTTOM(4) + run(4, 12, 14),
    ]),
}

# ------------------------------------------------------------------------ keycodes
BASIC = {0x04 + i: f"KC_{c}" for i, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ")}
BASIC.update({0x1E + i: f"KC_{(i + 1) % 10}" for i in range(10)})
BASIC.update({0x3A + i: f"KC_F{i + 1}" for i in range(12)})
BASIC.update({0x59 + i: f"KC_P{(i + 1) % 10}" for i in range(10)})
BASIC.update({
    0x28: "KC_ENT", 0x29: "KC_ESC", 0x2A: "KC_BSPC", 0x2B: "KC_TAB", 0x2C: "KC_SPC", 0x2D: "KC_MINS", 0x2E: "KC_EQL",
    0x2F: "KC_LBRC", 0x30: "KC_RBRC", 0x31: "KC_BSLS", 0x33: "KC_SCLN", 0x34: "KC_QUOT", 0x35: "KC_GRV", 0x36: "KC_COMM",
    0x37: "KC_DOT", 0x38: "KC_SLSH", 0x39: "KC_CAPS", 0x46: "KC_PSCR", 0x49: "KC_INS", 0x4A: "KC_HOME", 0x4B: "KC_PGUP",
    0x4C: "KC_DEL", 0x4D: "KC_END", 0x4E: "KC_PGDN", 0x4F: "KC_RGHT", 0x50: "KC_LEFT", 0x51: "KC_DOWN", 0x52: "KC_UP",
    0x53: "KC_NUM", 0x54: "KC_PSLS", 0x55: "KC_PAST", 0x56: "KC_PMNS", 0x57: "KC_PPLS", 0x58: "KC_PENT", 0x63: "KC_PDOT",
    0x65: "KC_APP", 0xA8: "KC_MUTE", 0xA9: "KC_VOLU", 0xAA: "KC_VOLD", 0xAB: "KC_MNXT", 0xAC: "KC_MPRV", 0xAE: "KC_MPLY",
    0xB2: "KC_CALC", 0xB4: "KC_WSCH", 0xBD: "KC_BRIU", 0xBE: "KC_BRID",
    0xE0: "KC_LCTL", 0xE1: "KC_LSFT", 0xE2: "KC_LALT", 0xE3: "KC_LGUI", 0xE4: "KC_RCTL", 0xE5: "KC_RSFT", 0xE6: "KC_RALT", 0xE7: "KC_RGUI",
    0x7013: "NK_TOGG", 0x7803: "BL_DOWN", 0x7804: "BL_UP", 0x7C00: "QK_BOOT", 0x7C03: "EE_CLR",
    # Stock switches with TO(2) / TO(0) and saves the choice itself. PDF() is QMK's
    # own "set the default layer and save it".
    0x5200: "PDF(0)", 0x5202: f"PDF({WIN_LAYER})",
})
# Lofree v14 custom keycodes -> this build. A pair is (on the Mac layers, on the Windows layers).
V14_KEYS = {
    0x7E00: "FN_SWAP", 0x7E01: "BT_DEV1", 0x7E02: "BT_DEV2", 0x7E03: "BT_DEV3", 0x7E04: "DEV_2G4",
    0x7E0B: ("KC_MCTL", "G(KC_TAB)"),     # F3: Mission Control; on Windows Task View (a guess: stock's handler isn't traced)
    0x7E0C: ("C(G(KC_Q))", "G(KC_L)"),    # lock the screen; the Windows one is a guess too
    0x7E0E: "LIGHT_NEXT", 0x7E0F: "FORCE_PAIR", 0x7E11: "TOUCH_TOGG", 0x7E12: "LIGHT_PREV",
}


def keyname(code, layer, unknown):
    if code == 0:
        return "XXXXXXX"
    if code == 1:
        return "_______"
    if 0x5220 <= code <= 0x523F:
        return f"MO({code & 0x1F})"
    name = BASIC.get(code) or V14_KEYS.get(code)
    if isinstance(name, tuple):
        name = name[layer in (WIN_LAYER, WIN_LAYER + 1)]
    if not name:
        unknown.add(code)
        return "XXXXXXX"
    return name


# --------------------------------------------------------------- reading the image
def load(path):
    """A .bin as it is; an Intel .hex as the bytes from 0x08000000."""
    raw = Path(path).read_bytes()
    if not raw.lstrip().startswith(b":"):
        return raw
    mem, base = {}, 0
    for line in raw.decode("ascii").split():
        b = bytes.fromhex(line[1:])
        if sum(b) & 0xFF:
            sys.exit(f"{path}: bad checksum in {line}")
        n, addr, kind, data = b[0], b[1] << 8 | b[2], b[3], b[4:-1]
        if kind == 0:
            mem.update({base + addr + i: v for i, v in enumerate(data)})
        elif kind == 4:
            base = (data[0] << 8 | data[1]) << 16
    lo = 0x08000000
    return bytes(mem.get(a, 0xFF) for a in range(lo, max(mem) + 1))


PORTS = {0x40000000: "A", 0x40000400: "B", 0x40000800: "C", 0x40000C00: "D"}
ROW_PINS = ["A0", "A1", "A2", "A3", "A4", "C13"]


def pin_runs(img):
    """Runs of 32-bit words that are all pins (port base + pin number), word-aligned."""
    runs, i = [], 0
    while i + 4 <= len(img):
        j, pins = i, []
        while j + 4 <= len(img):
            v = struct.unpack_from("<I", img, j)[0]
            if (v & ~0xFF) not in PORTS or (v & 0xFF) > 15:
                break
            pins.append(PORTS[v & ~0xFF] + str(v & 0xFF))
            j += 4
        if len(pins) >= 4:
            runs.append((i, pins))
        i = j + 4 if pins else i + 4
    return runs


def tables(img):
    """USB IDs, column pins, row pins and the default keymap of a stock image."""
    out = {}
    for m in re.finditer(rb"\x12\x01[\x00\x10]\x02.{4}\x8d\x38", img, re.S):   # device descriptor, VID 388d
        out["pid"], out["bcd"] = struct.unpack_from("<HH", img, m.start() + 10)
    # QMK's matrix code holds the columns and then the rows in one table.
    for _, pins in pin_runs(img):
        rows = [p for p in pins if p in ROW_PINS]
        if len(pins) >= 12 and rows and pins[-len(rows):] == rows and len(rows) >= 4:
            out["cols"], out["rows"] = pins[:-len(rows)], rows
    name = re.search(rb"Flow2-\d+@Lofree", img)   # the Bluetooth name the board gives when pairing
    if name:
        out["bt_name"] = name.group().decode()
    if "cols" not in out:
        return out
    R, C = len(out["rows"]), len(out["cols"])
    size = R * C * 2
    for i in range(0, len(img) - size * LAYERS, 2):          # layer 0 starts with Esc, layer 4 with QK_BOOT
        if img[i:i + 2] == b"\x29\x00" and img[i + 4 * size:i + 4 * size + 2] == b"\x00\x7c":
            out["keymap_at"] = i
            out["keymap"] = [[list(struct.unpack_from(f"<{C}H", img, i + l * size + r * C * 2)) for r in range(R)] for l in range(LAYERS)]
            break
    return out


def show(t):
    print(f"USB           388d:{t.get('pid', 0):04x}, device version {t.get('bcd', 0) >> 8:x}.{t.get('bcd', 0) & 0xFF:02x}")
    print(f"columns ({len(t.get('cols', []))})  {' '.join(t.get('cols', []))}")
    print(f"rows ({len(t.get('rows', []))})     {' '.join(t.get('rows', []))}")
    if "keymap" in t:
        print(f"keymap        at {0x08000000 + t['keymap_at']:#010x}")
        for l, layer in enumerate(t["keymap"]):
            print(f"  layer {l}")
            for row in layer:
                print("    " + " ".join("  . " if v == 1 else f"{v:04x}" for v in row))


# --------------------------------------------------------------------------- writing
def num(x):
    return int(x) if x == int(x) else x


def generate(variant, t, force):
    spec, out = SPECS[variant], SRC / variant
    if out.exists() and not force:
        sys.exit(f"{out} exists. Pass --force to write it again (its Vial UID is kept).")
    R, C = len(t["rows"]), len(t["cols"])
    keys = [k for row in spec["rows"] for k in row]
    pos = [(k[0], k[1]) for k in keys]
    assert len(set(pos)) == len(pos), "a matrix position is listed twice"
    used = {(r, c) for layer in t["keymap"] for r in range(R) for c in range(C) if layer[r][c] not in (0, 1)}
    if used - set(pos):
        sys.exit(f"the image's keymap has keys at {sorted(used - set(pos))}, which the layout doesn't list")
    tap = (R - 1, 7)                                           # touch.h: TOUCH_TAP_ROW, TOUCH_TAP_COL
    assert tap not in pos and all(l[tap[0]][tap[1]] in (0, 1) for l in t["keymap"]), "the touch bar's tap slot is a key here"
    assert (0, 0) in pos and (R - 2, 0) in pos, "Esc and Left Shift (the DFU hatch) must be (0,0) and (rows-2,0)"
    enter = next((r, c) for l in t["keymap"][:1] for r in range(R) for c in range(C) if l[r][c] == 0x28)

    # keyboard.json
    layout, y = [], 0
    for row in spec["rows"]:
        x = 0
        for k in row:
            w, h = (k[2] if len(k) > 2 else 1), (k[3] if len(k) > 3 else 1)
            e = {"matrix": [k[0], k[1]], "x": num(x), "y": y}
            if w != 1:
                e["w"] = w
            if h != 1:
                e["h"] = h
            layout.append(e)
            x += w
        y += 1
    kb = {"keyboard_name": spec["name"], "usb": {"pid": f"0x{t['pid']:04X}", "device_version": "0.1.0"},
          "matrix_pins": {"cols": t["cols"], "rows": t["rows"]}}
    text = json.dumps(kb, indent=4)[:-2] + ',\n    "layouts": {\n        "LAYOUT": {\n            "layout": [\n'
    text += ",\n".join("                " + json.dumps(e) for e in layout) + "\n            ]\n        }\n    }\n}\n"
    json.loads(text)

    # keymap.c
    unknown, body = set(), []
    for l, layer in enumerate(t["keymap"]):
        lines = ["        " + ", ".join(keyname(layer[k[0]][k[1]], l, unknown) for k in row) for row in spec["rows"]]
        body.append(f"    [{l}] = LAYOUT(\n" + ",\n".join(lines) + "\n    )")
    keymap = f"""// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright 2026 the lofree-flow2-vial authors
// Stock keymap, read from Lofree's firmware image by tools/gen_variant.py (USB 388d:{t['pid']:04x},
// device version {t['bcd'] >> 8:x}.{t['bcd'] & 0xFF:02x}). Layers 0 and 1 are the Mac base and Fn layers, 2 and 3 the
// Windows ones. Fn + N and Fn + M switch (stock: TO(2) / TO(0); here PDF(), which saves it).
// Stock's own keycodes are this build's custom ones (settings.h) or plain QMK ones; where
// stock's handler isn't traced the choice is marked as a guess in tools/gen_variant.py.
// Touch bar (touch.c): slides are encoder 0 below; a tap is matrix ({tap[0]},{tap[1]}), which has no
// switch and isn't in LAYOUT(), so it starts as KC_NO (nothing, as stock) on every layer.
#include QMK_KEYBOARD_H
#include "settings.h"

// clang-format off
const uint16_t PROGMEM keymaps[][MATRIX_ROWS][MATRIX_COLS] = {{
{(',' + chr(10)).join(body)}
}};

#ifdef ENCODER_MAP_ENABLE
// Touch bar slides, as stock: volume, brightness with Fn. Clockwise = slide up.
const uint16_t PROGMEM encoder_map[][NUM_ENCODERS][NUM_DIRECTIONS] = {{
    [0] = {{ENCODER_CCW_CW(KC_VOLD, KC_VOLU)}},
    [1] = {{ENCODER_CCW_CW(KC_BRID, KC_BRIU)}},
    [2] = {{ENCODER_CCW_CW(KC_VOLD, KC_VOLU)}},
    [3] = {{ENCODER_CCW_CW(KC_BRID, KC_BRIU)}},
    [4] = {{ENCODER_CCW_CW(_______, _______)}},
    [5] = {{ENCODER_CCW_CW(_______, _______)}},
}};
#endif
"""

    # vial.json: the Mac variant's, with this board's name, ID, matrix and picture.
    vial = json.loads((SRC / "mac_100" / "keymaps" / "vial" / "vial.json").read_text())
    vial.update(name=spec["name"], productId=kb["usb"]["pid"], matrix={"rows": R, "cols": C})
    kle, side = [], {0: "0,1\n\n\n\n\n\n\n\n\ne", 1: f"{tap[0]},{tap[1]}", 2: "0,0\n\n\n\n\n\n\n\n\ne"}   # the touch bar, beside the keys
    for i, row in enumerate(spec["rows"]):
        line = []
        for k in row:
            props = {}
            if len(k) > 2 and k[2] != 1:
                props["w"] = k[2]
            if len(k) > 3:
                props["h"] = k[3]
            if props:
                line.append(props)
            line.append(f"{k[0]},{k[1]}")
        if i in side:
            line += [{"x": 0.5}, side[i]]
        kle.append(line)
    vial["layouts"] = {"keymap": kle}
    custom = ",\n".join("    " + json.dumps(c) for c in vial.pop("customKeycodes"))
    rows = ",\n".join("      " + json.dumps(r) for r in vial.pop("layouts")["keymap"])
    head = json.dumps({k: v for k, v in vial.items() if k != "matrix"}, indent=2)[:-2]
    vial_text = f'{head},\n  "customKeycodes": [\n{custom}\n  ],\n  "matrix": {json.dumps(vial["matrix"])},\n  "layouts": {{\n    "keymap": [\n{rows}\n    ]\n  }}\n}}\n'
    json.loads(vial_text)

    # Vial's UID names the board to the Vial app. Keep the one a folder already has.
    cfg = out / "keymaps" / "vial" / "config.h"
    old = re.search(r"VIAL_KEYBOARD_UID \{([^}]*)\}", cfg.read_text()) if cfg.exists() else None
    uid = old.group(1).strip() if old else ", ".join(f"0x{b:02X}" for b in secrets.token_bytes(8))
    vial_cfg = f"""// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright 2026 the lofree-flow2-vial authors
#pragma once

#define VIAL_KEYBOARD_UID {{ {uid} }}

/* Hold Esc + Enter to unlock Vial. */
#define VIAL_UNLOCK_COMBO_ROWS {{ 0, {enter[0]} }}
#define VIAL_UNLOCK_COMBO_COLS {{ 0, {enter[1]} }}
"""
    config = f"""// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright 2026 the lofree-flow2-vial authors
#pragma once

/* A board with Lofree's Windows layout: layers 2 and 3 are the Windows base and Fn
 * layers, and the radio is told which base layer is in use (radio.c). */
#define FLOW2_WIN_LAYER {WIN_LAYER}

/* F4 on these boards' stock is "WWW search" (the Mac board: Cmd + Space). For FN_SWAP, settings.c. */
#define FLOW2_F4 KC_WSCH
"""
    if t.get("bt_name", "Flow2-100@Lofree") != "Flow2-100@Lofree":   # radio.c's default
        config += f"""
/* The Bluetooth name this board's stock gives when pairing (radio.c). */
#define FLOW2_BT_NAME "{t['bt_name']}"
"""
    for rel, content in (("keyboard.json", text), ("config.h", config), ("keymaps/default/keymap.c", keymap),
                         ("keymaps/vial/keymap.c", keymap), ("keymaps/vial/vial.json", vial_text), ("keymaps/vial/config.h", vial_cfg),
                         ("keymaps/vial/rules.mk", (SRC / "mac_100" / "keymaps" / "vial" / "rules.mk").read_text())):
        p = out / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
    print(f"wrote {out.relative_to(HERE)}: {len(pos)} keys, {R} x {C} matrix, USB 388d:{t['pid']:04x}")
    if unknown:
        print("  stock keycodes without a translation, now XXXXXXX: " + ", ".join(f"{u:#06x}" for u in sorted(unknown)))


def main():
    args = [a for a in sys.argv[1:] if a != "--force"]
    if len(args) == 2 and args[0] == "--tables":
        show(tables(load(args[1])))
    elif len(args) == 2 and args[0] in SPECS:
        t = tables(load(args[1]))
        if "keymap" not in t or "pid" not in t:
            show(t)
            sys.exit("could not find the USB ID, the matrix pins and the keymap in this image")
        generate(args[0], t, "--force" in sys.argv)
    else:
        sys.exit(__doc__ + "\nVariants with a layout here: " + ", ".join(SPECS))


if __name__ == "__main__":
    main()
