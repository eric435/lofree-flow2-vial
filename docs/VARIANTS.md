# Variants

One source, five boards. The shared code is at the top of `vial/keyboards/lofree/flow2/`; each variant's folder holds only its matrix, layout and keymaps, and for the Windows boards a small `config.h`.

| Variant | Board | Stock USB ID | Matrix | Status |
|---|---|---|---|---|
| `mac_100` | 100 keys, Mac layout (OE926) | `388d:0027` | 6 × 18 | **Tested on one keyboard** (the `v0.2.0` build, 2026-12-18, and `v0.1.0` before it; what was checked: the README's status table) |
| `mac_84` | 84 keys, Mac layout (OE927) | `388d:0028` | 6 × 15 | **Predicted**, built. Never on a keyboard, and no firmware image of this board has been seen ([how it was predicted](#the-mac-84-key-board-predicted)) |
| `win_100` | 100 keys, Windows layout | `388d:0003` | 6 × 18 | Built. Never on a keyboard |
| `win_84` | 84 keys, Windows layout | `388d:0002` | 6 × 15 | Built. Never on a keyboard |
| `win_68` | 68 keys, Windows layout | `388d:0001` | 5 × 15 | Built. Never on a keyboard |

"Windows layout" is the board with three keys left of the space bar, Fn right of it, and (100 and 84 keys) a Print Screen key between F12 and Delete. Its stock firmware has both a Mac and a Windows base layer.

## Builds

What `./build.sh <variant>` gives from the current source with Arm GNU Toolchain 15.3.Rel2 (`TOUCH_MODE=3`, keymap `vial`). The `mac_100` image is the one tested on a keyboard, released as `v0.2.0`. **`mac_84` and the three `win_*` images have not been on any keyboard.** The hashes are here so that two people can tell whether they built the same thing.

| Variant | Size | Left below 64 KiB | SHA-256 |
|---|---|---|---|
| `mac_100` | 64,000 | 1,536 | `caed9fa4d0c0defe274d0991e8d66e273b63ab39408b43d2e5d0750ff16bd78c` |
| `mac_84` | 63,744 | 1,792 | `b6f1db9dbb01f59d43f06c20985a32da93789beff8a8282fd4512f75697125d5` |
| `win_100` | 64,000 | 1,536 | `ef81bd0383fecef059156c76eed3852b35064566739909a0f6e6f9966531d3fc` |
| `win_84` | 63,744 | 1,792 | `533834ed7da7c5b1c027e0872399bdfec1c0e128a3c069ac7671c559217bb27b` |
| `win_68` | 63,488 | 2,048 | `4c3443b3a2bc7b19aacb8b2d3938a65eea3ca232060c7c5a7552d9d01f3eb07c` |

Update the row whenever a variant's source changes, and add a hash to `KNOWN_IMAGES` in `flow2.py` only after that image was confirmed on a keyboard.

### The "Sleep now" key, compared with v0.1.0

On the four variants there were then (all but `mac_84`), against the same variant's `v0.1.0` build: two DIFFERS on the DFU-critical list, both intended, everything else identical or address-only (`deep_sleep`, `sleep_stop` and every DFU route included).

- `process_record_kb`: a key press sets or clears the request (a flag and a time), and the function returns `false` for the new keycode. `QK_BOOT` passes as before.
- `housekeeping_task_kb`: the idle condition is also true when the request is due. That check is one pass over the rows and never waits. The compiler also moved some code around it.

`tools/emulate_vial.py` passes on those four, against each board's own stock: every compared key on the Mac and Windows layers, and every route into DFU mode.

### The v0.1.0 builds, compared with the builds before

The `v0.1.0` builds are tied back to earlier ones in three steps, each checked by itself. The start of the chain, `32cd9788…`, is the image the tested keyboard was running until 2026-12-16 (found by dumping it before the flash); the end of it, the `v0.1.0` `mac_100` build, was flashed and tested that day.

1. **The split into variants** (next section): the build before it, `32cd9788…`, against the first builds from the split source.
2. **Source fixes without a change for the Mac board** (comments, licence lines, the Bluetooth name and USB ID sent to the radio taken from each variant, the `default` keymap made to build). Each variant was built with its previous `BUILD_ID` forced and compared byte for byte with its previous image: `mac_100` **identical**; `win_100` one byte (the product ID sent to a 2.4 GHz dongle, `27` → `03`); `win_84` and `win_68` differ in `radio_select` (8 bytes longer: the 15-character name) and the name itself, every function on the DFU-critical list identical or address-only.
3. **The time limit on the cable wait.** Against step 2's builds, on all four: one DIFFERS, `bootloader_jump` (the loop counts down from 400,000,000 as well as up to 100,000, and leaves for `dfu_now` on either); 7 identical, 16 address-only.

So against `32cd9788…` the `v0.1.0` `mac_100` build has exactly one DIFFERS, `bootloader_jump`, and the Windows boards have that one on top of those in the table below.

### Compared with the build before the split

The figures in this section are those of the first builds from the split source (`mac_100` `b387a2dd…`), not of later ones. `tools/compare_images.py`, old = the single-folder source's build (`32cd9788…cad2`, newer than the `93df542d…` image of the 2026-12-15 tests; it ran on the tested keyboard until 2026-12-16), DFU-critical list (24 functions):

| Variant | Result |
|---|---|
| `mac_100` | 6 bytes differ in the whole image, all of them the `BUILD_ID`. Every function identical. With the old ID forced, the image is byte for byte `32cd9788…` |
| `win_100` | No DIFFERS: 7 identical, 17 address-only |
| `win_84` | 3 DIFFERS, all from the matrix size. `matrix_scan_kb` and `housekeeping_task_kb` read 16-bit rows instead of 32-bit ones (15 columns fit in 16 bits), so the DFU hatch reads row 4 at byte offset 8 instead of 16. `deep_sleep` loops over 15 columns instead of 18 |
| `win_68` | The same 3, plus 5 rows instead of 6: the hatch reads Left Shift in row 3 (offset 6), and `deep_sleep` arms 5 row lines |

In all four `deep_sleep` has one caller (`housekeeping_task_kb`), and the only `wfi` besides ChibiOS's idle thread is in `sleep_stop`.

`tools/emulate_vial.py` ran on `mac_100` only at that time, and passed.

## The Mac 84-key board: predicted

Nobody has sent a firmware image of this board, so `mac_84` is put together from other sources.

| What | From | How sure |
|---|---|---|
| USB ID `388d:0028`, 6 × 15 matrix, where each key sits, the factory keymap | Two owners who read their keyboards over VIA and published it: [bcalik](https://github.com/bcalik/lofree-flow2-mac-agent) and [fsrmqi](https://github.com/fsrmqi/luofei-vivify) | Read from the real board. The base layer is the same on both; a few codes on the Fn layers differ, so there are at least two stock versions |
| Key sizes | Lofree's VIA file for this board, in bcalik's repository | Lofree's own |
| Matrix pins: those of `win_84` | The 100-key boards have the same pins in both layouts. [samkey84](https://github.com/sameid/samkey84) traced the same pins on an 84-key board | **Assumed** |
| Cable line, slider, radio, touch bar, lights, SPI flash, Bluetooth name `Flow2-84@Lofree` | The other boards | **Assumed** |
| Lofree's own keycodes (lock screen, F4, Fn + Tab and so on) | What the key does on the Mac 100-key board. The code numbers differ between stock versions, so `V14_KEYS` in `tools/gen_variant.py` doesn't apply | Likely |
| The screenshot key left of Delete: Shift + Cmd + 4, with Fn Shift + Cmd + 3 | Nothing: stock's codes `0x7E0D` and `0x7E0E` aren't traced | **A guess** |

**What `flow2.py` checks before it writes this image.** The owner's dump must have these matrix pins, this USB ID **and** the factory base layer that both owners read (`PREDICTED` in `flow2.py`). The third check is only for this board: it shows that every key, those of the DFU shortcuts included, sits where the build expects it. If anything differs, nothing is written. It can't check the other assumed hardware ([FLASHING.md](FLASHING.md#what-the-board-check-covers)).

**QMK Toolbox checks none of this.** The `.hex` file is only for a board whose dump `flow2.py` has already matched.

**Static comparison** (24 functions): against `win_84`, no DIFFERS (6 identical, 18 address-only). Against the tested `mac_100` `v0.2.0`, 3 DIFFERS, all from the 15 columns and the same as `win_84`'s: `matrix_scan_kb` and `housekeeping_task_kb` read 16-bit rows, `deep_sleep` loops over 15 columns.

**Emulator:** `ALL PASS`, 78 base-layer keys and every route into DFU mode. With no real dump, the stock file was a stand-in: Lofree's v14 84-key image with fsrmqi's published keymap and this USB ID put in. So it shows that the build has the published keymap; it says nothing about the assumed pins.

When a dump turns up: run `python3 tools/gen_variant.py --tables` on it, compare the pins and the keymap, look at the assumed hardware, and replace this section with what it says.

## What differs between the variants

Everything else is the same code.

| | `mac_100` (and `mac_84`, except as noted) | `win_*` |
|---|---|---|
| Matrix pins, layout, USB product ID | its own (`mac_84`: [predicted](#the-mac-84-key-board-predicted)) | its own, read from Lofree's v14 image |
| Vial UID | its own (random) | its own (random, made by `tools/gen_variant.py`) |
| Bluetooth name and 2.4 GHz USB ID told to the radio | `Flow2-100@Lofree`, `388d:0027` (`mac_84`: `Flow2-84@Lofree`, `388d:0028`) | as their stock: `Flow2-100@Lofree`, `Flow2-84@Lofree` or `Flow2-68@Lofree` (`FLOW2_BT_NAME`), and the board's own product ID |
| Layers 2 and 3 | empty | Windows base and Fn layers (`FLOW2_WIN_LAYER 2`) |
| F4 in the `FN_SWAP` table (`settings.c`) | Cmd + Space | "WWW search", as their stock (`FLOW2_F4`) |
| Radio command `A7 81` | never sent | sent while the Windows base layer is in use (`radio_os()`) |

Three things are derived from the matrix size instead of being set per variant, and `tools/gen_variant.py` refuses a board where they don't hold:

- **The DFU hatch** reads Esc at (0,0) and Left Shift at column 0 of the row above the bottom one.
- **The touch bar's tap** is the bottom row's column 7, which has no switch on any of the five.
- **Bootmagic** (Esc held while plugging in) reads (0,0).

## The Windows-layout keymap

Read from Lofree's v14 images by `tools/gen_variant.py`; basic keycodes are copied as they are.

- **Mac / Windows.** Layers 0 and 1 are the Mac base and Fn layers, 2 and 3 the Windows ones. **Fn + N** switches to Windows, **Fn + M** to Mac. Stock does it with `TO(2)` / `TO(0)` and saves the choice with its own code; here the keys are QMK's `PDF(2)` / `PDF(0)`, which set the default layer and save it. Erasing the settings (Fn + Left Shift + Backspace) goes back to Mac, layer 0.
- **Told to the radio.** Stock sends the radio `A7 80` at every start and on switching to Mac, and `A7 81` on switching to Windows (v14 100-key image, `0x080046C0` and `0x080050DE`; the Mac board's stock has the same code). This build does the same. What the radio module does with it is **not decoded**.
- **Guesses**, because stock's handler for these keycodes wasn't traced: on the Windows Fn layer F3 is Win + Tab (Mac layer: Mission Control) and Fn + Delete is Win + L (Mac layer: Ctrl + Cmd + Q). Stock uses one keycode for both layers.
- **Not translated** (the key does nothing, `XXXXXXX`): stock keycode `0x7E10` on **Fn + Insert** of the 84-key board, and `0x7E14` on **Fn + Tab** of the 68-key board. The second toggles a saved setting bit in stock; it probably switches the number row to F1–F12, which the 68-key board otherwise lacks. Until it is traced, put F keys where you want them in Vial.
- **Vial may show `PDF(2)` and `PDF(0)` as numbers** (`0x52E2`, `0x52E0`) if your Vial version doesn't know them. They work the same.
- **The key sizes in Vial's picture are the usual ones for these layouts, not measured.** The space bar and the keys beside it may be drawn slightly wrong. The matrix positions, which decide what a key does, come from the image.

## How much the stock firmwares share

Compared by aligning the disassembly of the Mac board's stock (`3075b0fa…`) with Lofree's v14 100-key image, branch targets masked: 77 % of the instructions are identical, and 96 % when runs that differ only in shifted addresses are counted. The column and row pins, the backlight pins, the USB configuration descriptor, both sleep regulator blobs and the radio chip check are the same bytes. The real edits are about 30 places, among them: the keymap, the USB IDs, and `matrix_task`, where v14 no longer has the block that doubled a first letter. The 84- and 68-key images use the first 15 of the same column pins; the 68-key one leaves out row pin A0.

This is why the same hardware is assumed. It is a comparison of firmware, not a look at the boards.

## Being the first on a variant

Nobody has run a `win_*` image. To test one for this project, follow [TESTING.md](TESTING.md). They are also published as [experimental `.hex` files for QMK Toolbox](https://github.com/eric435/lofree-flow2-vial/releases/tag/v0.2.0-toolbox). What you risk: if the matrix on your board is not what Lofree's image says, the keyboard can end up running a firmware with **no way back into DFU mode** ([FLASHING.md](FLASHING.md#what-the-board-check-covers)), and then only a debug probe helps. A wrong cable line (C15) takes away most of the ways back, but not the two shortcuts. The board check, and the fact that the pins come from Lofree's own firmware for that board, make this unlikely; nobody has shown it can't happen. If you go on, follow [FLASHING.md](FLASHING.md) to the letter, and check in this order after the flash, cable in and slider on wired:

1. Every key types, on the Mac layer and after Fn + N on the Windows layer.
2. Fn + Left Shift + Esc enters DFU mode. Then Esc + Left Shift held 2 s does too.
3. Vial sees the board; the picture matches your keys.
4. Only then: wireless, lights, touch bar, sleep ([FLASHING.md](FLASHING.md#after-flashing)).

If a key is dead or wrong, go back to stock (`flow2.py restore`) and report which key: the matrix position in the variant's `keyboard.json` is wrong.

## Adding a board

You need a stock image of it: the owner's own dump (`flow2.py backup`) or an update file from Lofree (the `.hex` files of Lofree's own firmware updater; ask Lofree's support for the one for your board).

1. `python3 tools/gen_variant.py --tables <image>` prints its USB ID, matrix pins and keymap. If it finds none, the firmware isn't the QMK build the others are: stop, this needs a look at the disassembly ([STOCK-NOTES.md](STOCK-NOTES.md)).
2. If the pins and the layout are those of an existing variant and only the firmware version differs, no new variant is needed: `flow2.py` already recognises the board.
3. Otherwise add its layout to `SPECS` in `tools/gen_variant.py` (which matrix position sits where, and how wide) and run `python3 tools/gen_variant.py <variant> <image>`. Translate any keycode it reports as unknown.
4. Add the variant to `BOARDS` in `flow2.py` (product ID, column pins, row pins), build it, and run the static comparison against a tested variant's `.elf` ([SAFETY.md](SAFETY.md)).
5. Add it to the tables above as built, not tested, until its owner has confirmed it.

Lofree's firmware files themselves stay out of the repository (`firmware/` is git-ignored): they are Lofree's.
