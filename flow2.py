#!/usr/bin/env python3
"""Safe helper for the Lofree Flow 2: back up, identify, flash and restore firmware.

Every write goes through the same checks:
  - exactly one keyboard in DFU mode,
  - the image fits in the 64 KiB that `restore` writes back,
  - the image is compared with your own stock dump, and every changed byte
    range is shown,
  - the image must be built for the board the dump came from (mac_100, mac_84,
    win_100, win_84 or win_68: read from both, see `board()`),
  - a board whose variant was predicted (mac_84) must also hold the factory keymap
    it was predicted from,
  - the keyboard that is plugged in is read before the write and must be that
    board too (a dump from another keyboard is refused),
  - the vector table must stay valid,
  - you type "flash" to confirm (or pass --yes; the installer asks with a menu),
  - the flash is read back and its hash compared before the keyboard restarts.

It never passes -t / --toolbox-mode to wb32-dfu-updater_cli. That mode can
erase the whole flash.

Commands:
  python3 flow2.py                           the installer: step by step, with the released
                                             image (Mac-layout 100-key board only)
  python3 flow2.py backup                    dump the keyboard twice and compare
  python3 flow2.py identify DUMP             say what firmware a dump holds
  python3 flow2.py flash IMAGE --stock DUMP  write an image, read it back, restart
  python3 flow2.py restore --stock DUMP      write your stock code back
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import os
import re
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STOCK_DIR = HERE / "firmware" / "stock"
TOOL = "wb32-dfu-updater_cli"

FLASH = 0x08000000
DUMP_SIZE = 262144        # read 256 KiB. Do not use 256000: it cuts off the end.
CODE_SIZE = 65536         # on the known firmware all code is in the first 64 KiB
PAGE = 256                # WB32FQ95 flash page

# First-64-KiB SHA-256 of stock firmware we know.
KNOWN = {
    "3075b0fa60066ea0000c27b828c2796d2cba8600e3efd90039ab4c50c81e39e9":
        "STOCK  Flow 2 full-size (100 keys), the firmware this port was made from",
}
KNOWN_STOCK = "3075b0fa60066ea0000c27b828c2796d2cba8600e3efd90039ab4c50c81e39e9"

# Lofree's own update images ("v14", USB device version 0.14), keyed by the SHA-256
# of the image. Like KNOWN_IMAGES below they are shorter than 64 KiB, so a keyboard
# that was updated with one starts with it. None has been on a keyboard of this
# project: they are the source of the win_* variants' pins and keymaps.
KNOWN_STOCK_IMAGES = {
    "387c3c5f1e5003d96b642ebaee8a224099ef33d99c01845ecad2e1f28d676047": (61828,
        "STOCK  Lofree's v14 image for the 100-key Windows layout (oe926, 388d:0003)"),
    "e2b003e8680c6808536d00f52078f29a4935c74587d2741fab1aac951fb8e0bd": (61528,
        "STOCK  Lofree's v14 image for the 84-key Windows layout (oe927, 388d:0002)"),
    "dfc811dd8e265f96b08caf35edc18a27480ddcb60968e2dff0d6bd88fc76691e": (62664,
        "STOCK  Lofree's v14 image for the 68-key Windows layout (oe928, 388d:0001)"),
}

# The boards this project has a variant for (vial/keyboards/lofree/flow2/<variant>).
# Stock is QMK, so its matrix pins sit in the image as one table of 32-bit words,
# port address + pin number, columns then rows; this project's images hold the same
# table (sleep.c). A board is recognised by that table together with the product
# ID in the USB device descriptor: variant -> (product ID, columns, rows).
_COLS15 = "C0 C1 C2 C3 A5 C4 C5 B0 B1 B10 B11 B12 B13 B14 B15"
BOARDS = {
    "mac_100": (0x0027, _COLS15 + " C6 C7 A15", "A0 A1 A2 A3 A4 C13"),
    "mac_84":  (0x0028, _COLS15, "A0 A1 A2 A3 A4 C13"),
    "win_100": (0x0003, _COLS15 + " C6 C7 A15", "A0 A1 A2 A3 A4 C13"),
    "win_84":  (0x0002, _COLS15, "A0 A1 A2 A3 A4 C13"),
    "win_68":  (0x0001, _COLS15, "A1 A2 A3 A4 C13"),
}
# No stock image of the Mac 84-key board has been seen. Its ID and keymap are from two
# owners who read them over VIA; its pins are assumed to be win_84's. So a dump must
# also hold this factory base layer, which is the same on both owners' boards (their Fn
# layers differ: two stock versions). It says where in the matrix each key sits, the keys
# of the DFU shortcuts included.
PREDICTED = {
    "mac_84": struct.pack(
        "<90H",
        0x29, 0xBE, 0xBD, 0x7E0B, 0x7E0F, 0x7803, 0x7804, 0xAC, 0xAE, 0xAB, 0xA8, 0xAA, 0xA9, 0x7E0D, 0x4C,
        0x35, 0x1E, 0x1F, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x2D, 0x2E, 0x2A, 0x4A,
        0x2B, 0x14, 0x1A, 0x08, 0x15, 0x17, 0x1C, 0x18, 0x0C, 0x12, 0x13, 0x2F, 0x30, 0x31, 0x4D,
        0x39, 0x04, 0x16, 0x07, 0x09, 0x0A, 0x0B, 0x0D, 0x0E, 0x0F, 0x33, 0x34, 0x00, 0x28, 0x4B,
        0xE1, 0x00, 0x1D, 0x1B, 0x06, 0x19, 0x05, 0x11, 0x10, 0x36, 0x37, 0x38, 0xE5, 0x52, 0x4E,
        0x5221, 0xE0, 0xE2, 0xE3, 0x00, 0x00, 0x2C, 0x00, 0x00, 0xE7, 0xE6, 0xE4, 0x50, 0x51, 0x4F),
}
# Only mac_100 has been on a keyboard. Say so wherever another one is named.
BOARDS_TESTED = {"mac_100"}


def _pin_words(pins: str) -> bytes:
    return b"".join(struct.pack("<I", 0x40000000 + 0x400 * "ABCD".index(p[0]) + int(p[1:])) for p in pins.split())


def usb_ids(data: bytes) -> list[tuple[int, int]]:
    """(product ID, device version) of every USB device descriptor with Lofree's vendor ID."""
    return [struct.unpack_from("<HH", data, m.start() + 10)
            for m in re.finditer(rb"\x12\x01[\x00\x10]\x02.{4}\x8d\x38", data, re.S)]


def board(data: bytes) -> str | None:
    """The variant a stock dump or one of this project's images belongs to, or None.

    Both must agree: the matrix pin table and the USB product ID. Two different
    answers in one file (a dump that holds parts of two firmwares) is None too.
    """
    pids = {pid for pid, _ in usb_ids(data[:CODE_SIZE])}
    found = [name for name, (pid, cols, rows) in BOARDS.items()
             if pid in pids and _pin_words(cols + " " + rows) in data[:CODE_SIZE]]
    return found[0] if len(found) == 1 else None


def as_predicted(stock: bytes, variant: str) -> bool:
    """Whether a stock dump holds the keymap a predicted variant was made from."""
    return variant not in PREDICTED or PREDICTED[variant] in stock[:CODE_SIZE]


# Every Vial firmware has this USB serial number (UTF-16, as in the string descriptor);
# Lofree's stock is VIA and has not. It tells a dump of a keyboard that already runs a
# build of this project from a stock dump, whatever the build's hash.
VIAL_MARK = "vial:f64c2b3c".encode("utf-16le")


def is_vial(data: bytes) -> bool:
    return VIAL_MARK in data[:CODE_SIZE]

# Images of this project, keyed by the SHA-256 of the image file itself. Shorter
# than 64 KiB, so a dump of a keyboard running one starts with the image and goes
# on with whatever was in the flash before. Add new ones only after they are tested
# on a keyboard.
KNOWN_IMAGES = {
    "93df542dacb9548ff2d48515b844b37d0a4bac78e32e960b709d9eff10683164": (62720,
        "VIAL  this project's Vial build, TOUCH_MODE=3 (tested on a keyboard 2026-12-15)"),
    "32cd9788bb7fff1f8233f808453790132cd0ab61b692ee3776bcb3564932cad2": (63744,
        "VIAL  this project's mac_100 build from before the split into variants "
        "(ran on a keyboard until 2026-12-16)"),
    "ea482343e1dabedf9b74dfcb27eeef9071de9ff20a7cecffc3512609e0deaa5b": (63744,
        "VIAL  this project's mac_100 build v0.1.0, TOUCH_MODE=3 (tested on a keyboard 2026-12-16)"),
    "caed9fa4d0c0defe274d0991e8d66e273b63ab39408b43d2e5d0750ff16bd78c": (64000,
        "VIAL  this project's mac_100 build v0.2.0, TOUCH_MODE=3 (tested on a keyboard 2026-12-18)"),
}

# What `install` puts on a keyboard: the released image, which must also be in
# KNOWN_IMAGES (tested on a keyboard). The hash is checked after the download, so
# neither GitHub nor the network has to be trusted.
RELEASE_TAG = "v0.2.0"
RELEASE_BOARD = "mac_100"
RELEASE_SHA = "caed9fa4d0c0defe274d0991e8d66e273b63ab39408b43d2e5d0750ff16bd78c"
REPO_URL = "https://github.com/eric435/lofree-flow2-vial"
RELEASE_URL = f"{REPO_URL}/releases/download/{RELEASE_TAG}/flow2_mac_100_touch3_vial.bin"
RELEASE_FILE = HERE / "firmware" / "release" / f"flow2_{RELEASE_BOARD}_{RELEASE_TAG}.bin"


def identify(data: bytes) -> str | None:
    """What a dump or image is, or None."""
    if (k := KNOWN.get(sha(data[:CODE_SIZE]))):
        return k
    for digest, (length, label) in {**KNOWN_STOCK_IMAGES, **KNOWN_IMAGES}.items():
        if len(data) >= length and sha(data[:length]) == digest:
            return label
    return None


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def stop(msg: str) -> None:
    sys.exit(f"\nSTOP: {msg}")


# --------------------------------------------------------------------------- DFU

def need_tool() -> None:
    if not shutil.which(TOOL):
        stop(f"{TOOL} is not installed. macOS: brew install {TOOL}")


def run_tool(*args: str) -> subprocess.CompletedProcess:
    if any(a in ("-t", "--toolbox-mode") for a in args):          # never
        stop("refusing to run the DFU tool in toolbox mode: it can erase the whole flash.")
    return subprocess.run([TOOL, *args], capture_output=True, text=True)


def dfu_devices() -> list[str]:
    return [l for l in run_tool("--list").stdout.splitlines() if l.startswith("Found DFU")]


def need_one_device() -> None:
    need_tool()
    found = dfu_devices()
    if not found:
        stop("no keyboard in DFU mode.\n"
             "  1. Set the keyboard's mode switch to wired and plug it straight into the computer.\n"
             "  2. Press Fn + Left Shift + Esc. The keyboard stops typing.\n"
             "  3. Run this command again.")
    if len(found) > 1:
        stop("more than one DFU device is connected. Unplug all but the keyboard.")
    print(found[0].strip())


def upload(path: Path, size: int, then: str = "") -> bytes:
    """Read `size` bytes of flash. `then` is added to the message if it fails."""
    r = run_tool("--upload", str(path), "--upload-size", str(size))
    if r.returncode != 0 or not path.exists():
        stop(f"reading the flash failed:\n{r.stdout}{r.stderr}{then}")
    data = path.read_bytes()
    if len(data) != size:
        stop(f"read {len(data)} bytes, expected {size}{then}")
    return data


def read_file(path: Path, what: str) -> bytes:
    try:
        return path.read_bytes()
    except OSError as e:
        stop(f"cannot read {what} {path}: {e.strerror}")


# ---------------------------------------------------------------------- analysis

def code_end(data: bytes) -> int:
    """Offset after the last byte that is not 0x00 or 0xFF (erased flash)."""
    for i in range(len(data) - 1, -1, -1):
        if data[i] not in (0x00, 0xFF):
            return i + 1
    return 0


def vector_problems(img: bytes) -> list[str]:
    if len(img) < 8:
        return [f"only {len(img)} bytes: too short to hold a vector table"]
    sp, reset = struct.unpack_from("<II", img, 0)
    bad = []
    if not (0x20000000 < sp <= 0x20040000 and sp % 4 == 0):
        bad.append(f"initial stack pointer {sp:#010x} is not in RAM")
    if not (reset & 1 and FLASH <= reset < FLASH + len(img)):
        bad.append(f"reset vector {reset:#010x} is not a Thumb address inside the image")
    return bad


def report(path: Path) -> bytes:
    data = read_file(path, "file")
    if data[:1] == b":" and data[:64].isascii():
        stop(f"{path} is an Intel HEX text file (an update file from Lofree?), not a dump.\n"
             "  tools/gen_variant.py --tables reads those.")
    if len(data) < 1024:
        stop(f"{path} is only {len(data)} bytes")
    first = data[:CODE_SIZE]
    end = code_end(data)
    sp, reset = struct.unpack_from("<II", data, 0)
    print(f"file          {path}  ({len(data)} bytes)")
    print(f"sha256 (all)  {sha(data)}")
    print(f"sha256 64 KiB {sha(first)}")
    print(f"vectors       stack {sp:#010x}, reset {reset:#010x}")
    print(f"code ends at  {FLASH + end:#010x}" +
          ("  (inside the first 64 KiB)" if end <= CODE_SIZE else "  (PAST 64 KiB: check before flashing)"))
    for p in vector_problems(data):
        print(f"WARNING       {p}")
    if not any(b not in (0, 0xFF) for b in data):
        print("WARNING       the dump is empty. Read protection may be on. Do not use -t.")
    hints = [f"USB ID 388d:{pid:04x} version {ver >> 8:x}.{ver & 0xFF:02x} (Lofree)" for pid, ver in usb_ids(first)]
    if b"\x06\x60\xff\x09\x61" in data:
        hints.append("VIA raw HID (QMK)")
    if b"\xef\xbe\xad\xde" in data:
        hints.append("QMK bootloader_jump magic 0xDEADBEEF")
    if is_vial(data):
        hints.append("Vial (USB serial number vial:f64c2b3c)")
    print(f"looks like    {', '.join(hints) if hints else 'nothing recognised'}")
    known, variant = identify(data), board(data)
    print()
    if known:
        print(f"KNOWN: {known}")
    if variant:
        print(f"BOARD: {variant}  (matrix pins and USB product ID both match)"
              + ("" if variant in BOARDS_TESTED else "\n       This variant is BUILT BUT NOT YET TESTED on a keyboard (docs/VARIANTS.md)."))
    if is_vial(data):
        print("This is a Vial firmware, not Lofree's stock"
              + ("." if known else ": a build that has NOT been tested on a keyboard\n"
                 "(only an image listed as KNOWN: VIAL has).")
              + "\nIf it is a dump of your keyboard, it is NOT a stock backup: `restore` would write\n"
                "this firmware back, not Lofree's. Keep the dump you made before your first flash.")
    elif sha(first) == KNOWN_STOCK:
        print("Next: build the Vial image (docs/BUILDING.md), then flash it (docs/FLASHING.md).")
    elif variant in PREDICTED and as_predicted(data, variant):
        print("MATCHES what the project predicted for this board: the matrix pins, the USB ID and\n"
              "where every key sits. `flash` accepts it. You would be the FIRST, and the cable line,\n"
              "slider, radio, touch bar and lights are assumed, not checked: read docs/TESTING.md,\n"
              "stage 2, first. Keep this dump: `restore` writes it back whatever its hash.")
    elif variant in PREDICTED:
        print("DOES NOT MATCH the factory keymap the project predicted for this board, so its keys\n"
              "may sit elsewhere in the matrix. Do not flash (`flash` refuses): docs/TESTING.md says\n"
              "how to report this output. Keep this dump.")
    elif variant and variant not in BOARDS_TESTED:
        print("Do not flash yet. Nobody has run this variant on a keyboard: docs/TESTING.md says\n"
              "how to report this output and what has to be checked first. Keep this dump:\n"
              "`restore` writes it back whatever its hash.")
    elif variant and not known:
        print("Do not flash yet. The board is recognised, but the project has not seen this\n"
              "firmware version, so the rest of the hardware may differ: docs/TESTING.md says how\n"
              "to report this output and have it compared. Keep this dump: `restore` writes it\n"
              "back whatever its hash.")
    elif not variant:
        print("UNKNOWN board. Neither a known firmware nor a matrix and USB ID this project has\n"
              "a variant for. Do not flash: read docs/FLASHING.md, 'Identify', and\n"
              "docs/VARIANTS.md, 'Adding a board'.")
    return data


# ------------------------------------------------------------------------ write

def diff_ranges(a: bytes, b: bytes, gap: int = 8) -> list[tuple[int, int]]:
    """Changed byte ranges [start, end). Ranges closer than `gap` bytes are merged."""
    out: list[list[int]] = []
    for i in (i for i in range(len(a)) if a[i] != b[i]):
        if out and i - out[-1][1] < gap:
            out[-1][1] = i + 1
        else:
            out.append([i, i + 1])
    return [(s, e) for s, e in out]


STAY_IN_DFU = ("\n  The flash may now hold part of an image. Keep the keyboard plugged in and in DFU\n"
               "  mode: do NOT unplug it, switch it off or restart it. Then:\n"
               "    - run the same command again (add --allow-unknown-device if it asks), or\n"
               "    - write your stock code back: python3 flow2.py restore --stock <your dump>")


def write_image(image: bytes, stock: bytes, label: str, yes: bool, allow_vectors: bool,
                allow_unknown_device: bool = False, restart: bool = True) -> None:
    if len(image) == 0 or len(image) % PAGE:
        stop(f"the image size ({len(image)}) must be a multiple of {PAGE} bytes")
    if len(image) > len(stock):
        stop("the image is larger than the stock dump; dump more of the flash first")
    if len(image) > CODE_SIZE:
        print(f"NOTE: the image is larger than 64 KiB ({len(image)} bytes).")
    problems = vector_problems(image)
    if problems:
        stop("the image would not boot:\n  " + "\n  ".join(problems))
    base = stock[:len(image)]
    if image[:8] != base[:8] and not allow_vectors:
        stop("the image changes the stack pointer or reset vector. A mistake here stops the\n"
             "keyboard from booting. Pass --allow-vector-change only if you are sure.")
    # The wrong variant would scan the wrong pins: no key would work, and neither would
    # the two DFU shortcuts. An image that names no board (a patched stock, say) passes.
    for_board, on_board = board(image), board(stock)
    if for_board and on_board and for_board != on_board:
        stop(f"this image is built for {for_board}, but your stock dump is from a {on_board} board.\n"
             f"  Build the right one: ./build.sh {on_board}")
    if for_board and not on_board:
        stop(f"this image is built for {for_board}, but your stock dump is not recognised as any\n"
             "  board of this project (python3 flow2.py identify <dump>). Nothing was written.")
    if for_board and is_vial(image) and not as_predicted(stock, for_board):
        stop(f"the {for_board} build was predicted, and your stock dump does not hold the factory keymap\n"
             "  it was predicted from: the keys may sit elsewhere in the matrix, the DFU shortcuts\n"
             "  included. Nothing was written. Please report it: docs/TESTING.md.")
    if not for_board:
        print("\nNOTE: this image names no board of this project, so it cannot be checked against\n"
              "the keyboard's matrix. A wrong matrix leaves no key and no DFU shortcut working.")
    ranges = diff_ranges(base, image)
    changed = sum(1 for x, y in zip(base, image) if x != y)

    print(f"\n{label}")
    print(f"  image     {len(image)} bytes, sha256 {sha(image)}")
    print(f"  known as  {identify(image) or 'not a known image (untested)'}")
    if for_board:
        print(f"  board     {for_board}, as your stock dump"
              + ("" if for_board in BOARDS_TESTED else "  (variant NOT YET TESTED on a keyboard)"))
    if not ranges:
        print("  changes   none: this is your stock code")
    else:
        print(f"  changes   {changed} bytes in {len(ranges)} ranges vs your stock dump:")
        for a, b in ranges[:20]:
            print(f"            {FLASH + a:#010x}-{FLASH + b:#010x}  ({b - a} bytes)")
        if len(ranges) > 20:
            print(f"            ... and {len(ranges) - 20} more")
    print(f"  writes    {FLASH:#010x}-{FLASH + len(image):#010x}. Flash above it is not touched.")

    need_one_device()
    # The dump says which board the owner has; the keyboard on the cable may be another
    # one (two keyboards, a friend's dump). Read it and compare before writing anything.
    with tempfile.TemporaryDirectory() as tmp:
        print("reading the keyboard's first 64 KiB to check which board it is ...")
        on_device = upload(Path(tmp) / "device.bin", CODE_SIZE)
    device_board = board(on_device)
    print(f"  keyboard  {device_board or 'not recognised as a board of this project'}")
    for name, other in (("this image is built for", for_board), ("your stock dump is from", on_board)):
        if device_board and other and device_board != other:
            stop(f"{name} a {other} board, but the keyboard that is plugged in is a\n"
                 f"  {device_board}. Nothing was written. Use the dump and the image of this keyboard.")
    if not device_board and not allow_unknown_device:
        stop("the keyboard's flash is not recognised as any board of this project, so it cannot\n"
             "  be checked against the image. Nothing was written.\n"
             "  - If a write to this keyboard was just interrupted or failed its readback, that is\n"
             "    expected: run the same command again with --allow-unknown-device.\n"
             "  - Otherwise stop: this may be another keyboard (docs/VARIANTS.md, 'Adding a board').")
    if not yes:
        if not sys.stdin.isatty():
            stop("no terminal to confirm in. Pass --yes only after the owner has agreed.")
        if input('\nType "flash" to write this image: ').strip() != "flash":
            stop("not confirmed. Nothing was written.")

    with tempfile.TemporaryDirectory() as tmp:
        img_path, rb_path = Path(tmp) / "image.bin", Path(tmp) / "readback.bin"
        img_path.write_bytes(image)
        print("\nwriting ...")
        r = run_tool("--dfuse-address", f"{FLASH:#010x}", "--download", str(img_path))
        print(r.stdout.strip()[-400:])
        if r.returncode != 0:
            print(f"WARNING: the write command reported an error ({r.stderr.strip()[-200:]}).\n"
                  "The readback decides.")
        print("reading back ...")
        rb = upload(rb_path, len(image), then=STAY_IN_DFU)

    if rb != image:
        bad = diff_ranges(image, rb)
        stop("the readback does NOT match. The keyboard was NOT restarted.\n"
             f"  first difference at {FLASH + bad[0][0]:#010x}." + STAY_IN_DFU)
    print(f"readback matches: sha256 {sha(rb)}")
    if not restart:
        return
    run_tool("--reset")
    print("keyboard restarted. Check that every key types, then check the way back into\n"
          "DFU mode (Fn + Left Shift + Esc) before you do anything else.")


# --------------------------------------------------------------------- commands

def cmd_backup(args) -> None:
    STOCK_DIR.mkdir(parents=True, exist_ok=True)
    a, b = STOCK_DIR / f"{args.name}.bin", STOCK_DIR / f"{args.name}_check.bin"
    for p in (a, b):
        if p.exists():
            stop(f"{p} already exists. It may be your only stock backup: move it, or pass --name.")
    need_one_device()
    print(f"reading {DUMP_SIZE} bytes, twice ...")
    da, db = upload(a, DUMP_SIZE), upload(b, DUMP_SIZE)
    if da != db:
        stop("the two dumps differ. Do not flash anything. Check the cable and try again.")
    print(f"both dumps match.\n")
    report(a)
    print(f"\nCopy {a.name} to somewhere safe (not only this computer).\n"
          "Then restart the keyboard: wb32-dfu-updater_cli --reset")


def cmd_identify(args) -> None:
    report(args.dump)


def load_stock(path: Path) -> bytes:
    stock = read_file(path, "the stock dump")
    if vector_problems(stock):
        stop(f"{path} does not look like a firmware dump: " + "; ".join(vector_problems(stock)))
    if len(stock) < CODE_SIZE:
        stop(f"{path} is {len(stock)} bytes. A stock dump holds at least the first {CODE_SIZE} bytes\n"
             "of the flash (`flow2.py backup` reads 262144): this one is cut short.")
    if is_vial(stock):
        print(f"NOTE: {path} holds a Vial firmware, not Lofree's stock.")
    return stock


def cmd_flash(args) -> None:
    stock = load_stock(args.stock)
    image = read_file(args.image, "the image")
    if len(image) > CODE_SIZE:
        stop(f"the image is {len(image)} bytes, more than the {CODE_SIZE} bytes that `restore`\n"
             "writes back (stock's code fits in them). After a restore the image's tail\n"
             "would stay behind. Make the image smaller.")
    write_image(image, stock, f"FLASH {args.image}", args.yes, args.allow_vector_change,
                args.allow_unknown_device)


def stock_code(stock: bytes) -> bytes:
    """The part of a dump that `restore` writes: whole 64 KiB steps that cover the code."""
    return stock[:-(-code_end(stock) // CODE_SIZE) * CODE_SIZE]


def cmd_restore(args) -> None:
    stock = load_stock(args.stock)
    write_image(stock_code(stock), stock, f"RESTORE stock code from {args.stock}", args.yes, False,
                args.allow_unknown_device)


def saved_dumps() -> list[tuple[Path, bytes]]:
    return [(p, p.read_bytes()) for p in sorted(STOCK_DIR.glob("*.bin"))]


def save_dump(dump: bytes) -> Path:
    """Keep a dump in firmware/stock/, never over another file. The path it is in."""
    for p, data in saved_dumps():
        if data == dump:
            return p
    STOCK_DIR.mkdir(parents=True, exist_ok=True)
    n, path = 1, STOCK_DIR / "flow2_full.bin"
    while path.exists():
        n += 1
        path = STOCK_DIR / f"flow2_full_{n}.bin"
    path.write_bytes(dump)
    if path.read_bytes() != dump:
        stop(f"the backup was not saved correctly in {path}")
    return path


def get_release() -> bytes:
    """The released image: from firmware/release/ if it is there, else downloaded. Hash checked."""
    if not RELEASE_FILE.exists():
        print(f"downloading {RELEASE_URL}")
        RELEASE_FILE.parent.mkdir(parents=True, exist_ok=True)
        part = RELEASE_FILE.with_suffix(".part")
        r = subprocess.run(["curl", "-fsSL", "--proto", "=https", "-o", str(part), RELEASE_URL],
                           capture_output=True, text=True)
        if r.returncode != 0:
            stop(f"the download failed: {r.stderr}")
        part.replace(RELEASE_FILE)
    image = read_file(RELEASE_FILE, "the released image")
    print(f"image {RELEASE_FILE}\n  expected {RELEASE_SHA}\n  sha256   {sha(image)}")
    if sha(image) != RELEASE_SHA:
        RELEASE_FILE.unlink()
        stop("the file is not the released image. It was deleted.")
    return image


def read_keyboard() -> bytes:
    """The whole flash, read twice."""
    need_one_device()
    with tempfile.TemporaryDirectory() as tmp:
        dump, again = (upload(Path(tmp) / n, DUMP_SIZE) for n in ("a.bin", "b.bin"))
    print(f"read {DUMP_SIZE} bytes twice\n  sha256 {sha(dump)}\n         {sha(again)}\n"
          f"  first 64 KiB {sha(dump[:CODE_SIZE])}\n  firmware {identify(dump)}\n  board {board(dump)}")
    if dump != again:
        stop("the two reads differ")
    return dump


class Screen:
    """What `install` shows: short lines for the owner. Everything else goes to the log."""

    def __init__(self) -> None:
        folder = HERE / "firmware" / "logs"
        folder.mkdir(parents=True, exist_ok=True)
        self.path = folder / time.strftime("install-%Y%m%d-%H%M%S.log")
        self.log = self.path.open("a", encoding="utf-8", buffering=1)
        self.out = sys.stdout
        self.color = "NO_COLOR" not in os.environ

    def say(self, text: str = "") -> None:
        print(text, file=self.log)
        if not self.color:
            text = re.sub(r"\033\[\d*m", "", text)
        print(text, file=self.out, flush=True)

    def done(self, text: str) -> None:
        self.say(f"\033[32m✓\033[0m {text}")

    def work(self, text: str, job):
        """Run `job` with its output in the log, and a running clock on the screen."""
        print(f"\n--- {time.strftime('%H:%M:%S')} {text}", file=self.log)
        stopped, start = threading.Event(), time.monotonic()

        def clock() -> None:
            while True:
                print(f"\r  {text} ... {time.monotonic() - start:.0f} s", end="", file=self.out, flush=True)
                if stopped.wait(1):
                    return
        ticker = threading.Thread(target=clock, daemon=True)
        ticker.start()
        try:
            with contextlib.redirect_stdout(self.log):
                return job()
        except BaseException as e:
            print(f"{type(e).__name__}: {e}", file=self.log)
            raise
        finally:
            stopped.set()
            ticker.join()
            print("\r\033[K", end="", file=self.out, flush=True)

    def choose(self, options: list[tuple[str, str, str]]) -> str:
        """Show (key, title, explanation) options and return the key that was typed."""
        self.say()
        for key, title, text in options:
            self.say(f"  \033[1m{key}  {title}\033[0m\n     {text}\n")
        keys = [key for key, _, _ in options]
        names = ", ".join(keys[:-1]) + " or " + keys[-1]
        while True:
            print(f"Type {names}, then press Return: ", end="", file=self.out, flush=True)
            answer = sys.stdin.readline()
            if not answer:
                raise EOFError
            print(f"typed: {answer.strip()}", file=self.log)
            if answer.strip().lower() in keys:
                self.say()
                return answer.strip().lower()


def wait_for_keyboard(ui: Screen) -> None:
    if not dfu_devices():
        ui.say("\n\033[1mConnect your Flow 2\033[0m\n"
               "  1. Set the keyboard's switch to WIRED.\n"
               "  2. Plug its cable straight into this computer.\n"
               "  3. On the Flow 2, press Fn + Left Shift + Esc.\n\n"
               "Waiting for your keyboard ...")
        while not dfu_devices():
            time.sleep(1)
    while len(dfu_devices()) > 1:
        ui.say("More than one keyboard is in update mode. Unplug the others, then press Return.")
        sys.stdin.readline()
        return wait_for_keyboard(ui)


def install_write(ui: Screen, text: str, image: bytes, stock: bytes, restart: bool, allow_unknown: bool) -> str:
    """'ok', 'refused' (nothing was written) or 'unfinished' (the flash may be half-written)."""
    wait_for_keyboard(ui)
    ui.say("\033[1mDon't unplug or touch the Flow 2, and keep this window open.\033[0m")
    # Ctrl-C would stop the write half-way. The DFU tool inherits this too.
    before = signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        ui.work(text, lambda: write_image(image, stock, text, True, False, allow_unknown, restart))
        return "ok"
    except SystemExit as e:
        return "unfinished" if STAY_IN_DFU in str(e.code) else "refused"
    except Exception:
        return "unfinished"
    finally:
        signal.signal(signal.SIGINT, before)


def cmd_install(args) -> None:
    if not sys.stdin.isatty():
        stop("the installer asks the owner what to do, so it needs a terminal.")
    if not shutil.which(TOOL):
        sys.exit(f"One thing is missing. Install it with this command, then start again:\n\n  brew install {TOOL}\n")
    ui = Screen()
    try:
        install(ui)
    except (KeyboardInterrupt, EOFError):
        ui.say("\n\nStopped. If your Flow 2 doesn't type, start this again and choose q (Quit).")
    ui.say(f"\nTechnical details of this run: {ui.path.relative_to(HERE)}")


def install(ui: Screen) -> None:
    ui.say(f"\n\033[1mVial for the Lofree Flow 2\033[0m  ({RELEASE_TAG})\n"
           "Only for the 100-key keyboard with the Mac layout.\n\n"
           "The Flow 2 can't type during this. Use another keyboard, such as your MacBook's.\n")
    try:
        image = ui.work("Downloading Vial", get_release)
    except (SystemExit, OSError):
        ui.say("The download didn't work. Check your internet connection and start again.\n"
               "Your keyboard was not changed.")
        return
    ui.done("Vial is downloaded and checked")

    wait_for_keyboard(ui)
    ui.done("Keyboard found")
    try:
        dump = ui.work("Reading your keyboard", read_keyboard)
    except SystemExit:
        ui.say("Your keyboard couldn't be read reliably. Try another cable or USB port, then start again.\n"
               "Nothing was changed.")
        return

    # ---- is it the right keyboard, and is Lofree's firmware safe?
    variant, known = board(dump), identify(dump)
    if variant and variant != RELEASE_BOARD:
        ui.say("This is a different Flow 2 model, and this version of Vial doesn't fit it.\n"
               "Nothing was changed. To use your keyboard again, unplug it and plug it back in.\n"
               "You can help get your model supported: docs/TESTING.md")
        return
    if sha(dump[:CODE_SIZE]) == KNOWN_STOCK:
        state, backup = "stock", ui.work("Saving a backup", lambda: save_dump(dump))
        ui.done("It's the right keyboard: Flow 2, 100 keys, Mac layout")
        ui.done(f"Lofree's firmware is backed up: {backup.relative_to(HERE)}")
        ui.say("  Keep a copy of that file somewhere else too, such as a USB stick.")
    else:
        backup = next((p for p, d in saved_dumps() if sha(d[:CODE_SIZE]) == KNOWN_STOCK), None)
        if not backup and known:
            run_tool("--reset")
            ui.say("Your keyboard already runs Vial, but there is no backup of Lofree's firmware here.\n"
                   "Put your backup file in firmware/stock and start again. Nothing was changed.")
            return
        if not backup:
            ui.work("Saving a copy", lambda: save_dump(dump))
            ui.say("Your keyboard has a firmware version that hasn't been tested with this tool yet,\n"
                   "so it stops here to be safe. Nothing was changed.\n\n"
                   "  To use your keyboard again, unplug it and plug it back in.\n"
                   "  To get your version supported, see docs/TESTING.md.\n\n"
                   "Did an earlier update get interrupted? Then DON'T unplug it. Start this tool again\n"
                   "from the folder you used that time: your backup is there.")
            return
        ui.done(f"Lofree's firmware is already backed up: {backup.relative_to(HERE)}")
        state = "unknown" if not known else "current" if dump[:len(image)] == image else "older"
        if state == "unknown":
            ui.say("\nThis tool doesn't recognise the firmware on your keyboard.\n"
                   "Carry on only if an earlier update was interrupted, or you installed your own Vial build.")
            if ui.choose([("1", "Carry on", "You can then choose which firmware to put on."),
                          ("q", "Stop here", "Nothing is changed.")]) == "q":
                ui.say("Nothing was changed. If an update was interrupted, keep the keyboard plugged in.")
                return
    stock = load_stock(backup)

    # ---- 1 is always Lofree's firmware, 2 is always Vial
    tested = False
    while True:
        back = ("1", "Go back to Lofree's firmware", "Removes Vial.")
        vial = ("2", "Install Vial", "Replaces Lofree's firmware. You can go back at any time.")
        leave = ("q", "Quit", "Leaves your keyboard as it is.")
        if state == "stock" and not tested:
            ui.say("\n\033[1mYour keyboard has Lofree's original firmware. What do you want to do?\033[0m")
            back = ("1", "Do a test run first (recommended)",
                    "Writes Lofree's own firmware back. Your keyboard stays the same: this only\n"
                    "     checks that updating works.")
        elif state == "stock":
            ui.say("\n\033[1mReady to install Vial. What do you want to do?\033[0m")
            back = ("1", "Repeat the test run", "Writes Lofree's own firmware again. Your keyboard stays the same.")
            vial = ("2", "Install Vial (recommended)", vial[2])
        elif state == "current":
            ui.say(f"\n\033[1mYour keyboard already has this version of Vial ({RELEASE_TAG}). What do you want to do?\033[0m")
        elif state == "older":
            ui.say("\n\033[1mYour keyboard has another version of Vial. What do you want to do?\033[0m")
            vial = ("2", f"Change to Vial {RELEASE_TAG}", "This can reset your key layout: quit and save it in Vial first.")
        else:
            ui.say("\n\033[1mWhich firmware do you want on your keyboard?\033[0m")
            back = ("1", "Lofree's firmware", "The original, from your backup.")
            vial = ("2", "Vial", "The new firmware.")
            leave = ("q", "Quit", "Keep the keyboard plugged in if an update was interrupted.")
        choice = ui.choose([back, leave] if state == "current" else [back, vial, leave])

        if choice == "q":
            if state in ("unknown", "unfinished"):
                ui.say("Keep the keyboard plugged in and don't move its switch. Start this again to finish.")
            else:
                run_tool("--reset")
                ui.say("Your keyboard has restarted with the firmware it had.")
            return

        test = choice == "1" and state == "stock"
        what, data = ("Installing Vial", image) if choice == "2" else (
            "Test run: writing Lofree's firmware back" if test else "Putting Lofree's firmware back", stock_code(stock))
        result = install_write(ui, what, data, stock, not test, state in ("unknown", "unfinished"))
        if result == "unfinished":
            state = "unfinished"
            ui.say("\n\033[1mThat didn't finish. DON'T unplug your keyboard or move its switch.\033[0m\n"
                   "It can still be fixed from here. Choose below to try again.")
        elif result == "refused":
            ui.say("That couldn't be started, and nothing was changed. Check the cable and try again.")
        elif test:
            tested = True
            ui.done("The test run worked. Your keyboard still has Lofree's firmware.")
        elif choice == "1":
            ui.done("Lofree's original firmware is back. Your keyboard has restarted.")
            return
        else:
            ui.done("Vial is installed. Your keyboard has restarted.")
            ui.say("\n\033[1mNow try it\033[0m\n"
                   "  1. Type on the Flow 2 and check that every key works.\n"
                   "  2. Do the two quick safety checks in docs/INSTALL.md.\n"
                   "  3. Get Vial at https://get.vial.today to change your keys.\n\n"
                   "Want Lofree's firmware back? Start this tool again and choose 1.")
            return


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split("Commands:")[1])
    ap.set_defaults(fn=cmd_install)          # no command: the installer
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("install", help="step by step: back up, check, flash the released image (mac_100 only)")
    p.set_defaults(fn=cmd_install)
    p = sub.add_parser("backup", help="dump the keyboard twice, compare, identify")
    p.add_argument("--name", default="flow2_full", help="file name in firmware/stock/ (no .bin)")
    p.set_defaults(fn=cmd_backup)
    p = sub.add_parser("identify", help="say what firmware a dump holds")
    p.add_argument("dump", type=Path)
    p.set_defaults(fn=cmd_identify)
    for name, fn in (("flash", cmd_flash), ("restore", cmd_restore)):
        p = sub.add_parser(name, help=f"{name}, read back, restart only if it matches")
        if name == "flash":
            p.add_argument("image", type=Path)
            p.add_argument("--allow-vector-change", action="store_true")
        p.add_argument("--stock", type=Path, required=True, help="your own stock dump")
        p.add_argument("--allow-unknown-device", action="store_true",
                       help="write although the keyboard's flash is not recognised as a board "
                            "(only after an interrupted or failed write to this same keyboard)")
        p.add_argument("--yes", action="store_true",
                       help="skip the typed confirmation (only after the owner agreed)")
        p.set_defaults(fn=fn)
    args = ap.parse_args()
    try:
        args.fn(args)
    except KeyboardInterrupt:
        sys.exit("\nCancelled. If that was after \"writing ...\": the keyboard may hold half an image."
                 + STAY_IN_DFU)


if __name__ == "__main__":
    main()
