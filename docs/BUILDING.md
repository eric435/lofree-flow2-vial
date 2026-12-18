# Building

Building writes nothing to the keyboard. Flashing is a separate step ([FLASHING.md](FLASHING.md)).

## Tools

| Tool | For | macOS |
|---|---|---|
| Arm GNU Toolchain (`arm-none-eabi-gcc`, `objdump`, `nm`) | building, `compare_images.py` | `brew install --cask gcc-arm-embedded` |
| `git`, `make`, Python 3.9+ | building | Xcode command line tools |
| `uv` (optional) | `setup.sh` uses it for the venv if present | `brew install uv` |
| `wb32-dfu-updater_cli` | flashing only | `brew install wb32-dfu-updater_cli` |

The hashes in [VARIANTS.md](VARIANTS.md#builds) were made with **Arm GNU Toolchain 15.3.Rel2**, and only that version gives them. Homebrew's cask installs the newest release, which may be a later one: for the same bytes, download 15.3.Rel2 from [developer.arm.com](https://developer.arm.com/downloads/-/arm-gnu-toolchain-downloads) and put its `bin/` first in `PATH`. Another GCC version should give a working image with different bytes, but then it is an image nobody has built before: treat it as new ([SAFETY.md](SAFETY.md#the-gate-static-comparison-not-emulation)).

### Linux and Windows

Everything here was done on macOS. Not tried, but known to be needed on **Linux**:

- `wb32-dfu-updater_cli` is in few distributions: build it from [WestberryTech's source](https://github.com/WestberryTech/wb32-dfu-updater).
- Your distribution's `arm-none-eabi-gcc` is probably not 15.3.Rel2 (see above).
- Reading and writing in DFU mode without root needs a udev rule for the bootloader, `342d:dfa0`. QMK's rules file has it: `vial-qmk/util/udev/50-qmk.rules`.
- Vial and the status page need access to the keyboard's hidraw device (`388d`); see Vial's Linux instructions.

**Windows** has not been tried at all. The scripts are POSIX `sh` (WSL or MSYS2 would be needed), and the bootloader needs a WinUSB driver.

## One-time setup

```bash
./setup.sh
```

It fetches [vial-qmk](https://github.com/vial-kb/vial-qmk) at commit `dd43959ae5c08d8a28d38a1acf7b04e86b14a344` into `./vial-qmk` (git-ignored), with the four submodules the WB32 build needs (`lib/chibios`, `lib/chibios-contrib`, `lib/printf`, `lib/lufa`), and makes `vial-qmk/.venv` with vial-qmk's `requirements.txt` plus `qmk`. To use a checkout elsewhere, set `VIAL_QMK=/path/to/vial-qmk` for both `setup.sh` and `build.sh`.

## Build

```bash
./build.sh                      # mac_100, TOUCH_MODE=3, keymap vial
./build.sh win_84               # another variant: mac_100, win_100, win_84, win_68
./build.sh all                  # every variant
TOUCH_MODE=1 ./build.sh         # touch bar listen-only stage
./build.sh mac_100 default      # the plain keymap, without Vial (builds; never on a keyboard)
```

Output: `firmware/builds/flow2_<variant>_touch<TOUCH_MODE>_<keymap>.bin` and the matching `.elf` (symbols, for the checks below). The script pads the image to whole 256-byte flash pages and prints its size, the room left below 64 KiB, and its SHA-256.

The sizes and hashes the current source gives are in [VARIANTS.md](VARIANTS.md#builds). Only the `mac_100` one has been on a keyboard, released as `v0.2.0` (README, status). Add a hash to `KNOWN_IMAGES` in `flow2.py` only after that image has been confirmed on a keyboard.

### What the script does to the checkout

It replaces `vial-qmk/keyboards/lofree` with a copy of `vial/keyboards/lofree`, rewrites `vial-qmk/util/build_id.py`, and runs `make lofree/flow2/<variant>:vial` there. QMK also copies the `.bin` into the checkout's top folder, and builds in `.build/`. Nothing else in the checkout changes. **`util/build_id.py` stays rewritten** (`git status` there shows it modified): if you build another keyboard in the same checkout afterwards, it gets the last Flow 2 `BUILD_ID` instead of a random one. `git checkout util/build_id.py` puts it back.

Build with `build.sh`, not with `make` or `qmk compile` in the checkout: those take whatever `BUILD_ID` is in `util/build_id.py` (a random one upstream), don't pad the image to whole pages, and give other bytes than the hashes in VARIANTS.md. And never `make …:flash` or `qmk flash`: they write without the backup, the board check and the readback of `flow2.py` ([FLASHING.md](FLASHING.md)).

### Reproducible builds and BUILD_ID

Vial erases the keymap it has saved whenever the firmware's `BUILD_ID` changes, and upstream vial-qmk picks a random one per build. `build.sh` derives it instead from the vial-qmk commit plus `shasum -a 256` of every file the variant is built from (the shared files at the top of `vial/keyboards/lofree/flow2` and the variant's own folder), **including their relative paths**. So:

- the same source and toolchain give the same bytes (with `SOURCE_DATE_EPOCH=0`, `SKIP_GIT`, `SKIP_VERSION`);
- **any change to the shared source or to a variant's folder, or moving them, gives that variant a new ID: the saved Vial keymap is reset on the next flash.** Save it in Vial first (*File → Save current layout*) and load it afterwards;
- a change inside one variant's folder leaves the other variants' images byte for byte the same.

**Checking that a change did nothing.** `BUILD_ID=<6 hex digits> ./build.sh <variant>` builds with a given ID instead of the derived one. Give it the ID of the build before your change: if the hash is the same as before, the change did not alter the image at all. The split into variants was checked this way: the Mac image built from the split source with the old ID (`1bdace`) is `32cd9788…cad2`, the same as from the single-folder source. Don't flash a build made with a forced ID: its ID says nothing about its keymap.

**Any edit under `vial/keyboards/lofree/flow2` changes `BUILD_ID`**, a comment or the keyboard's `readme.md` included (for a variant's folder: that variant's ID only), and with it the hashes in VARIANTS.md and the owner's saved Vial keymap. Collect such edits and make them together with a real source change. To show that an edit changed nothing else, build once with the previous ID forced (below) and compare the hashes.

### TOUCH_MODE

The touch bar driver was brought up in stages; `rules.mk` and `build.sh` both default to 3.

| Mode | What it does | Status |
|---|---|---|
| 1 | Receives and counts frames, steps and taps. Sends nothing to the bar, makes no key events | Was on the keyboard; read path confirmed |
| 2 | Also answers the bar and sends it on / off / sleep commands | Built, skipped on hardware (3 differs from it only by sending the events on) |
| 3 | Also sends slides as encoder 0 turns and taps as the key at the bottom row's column 7: (5,7), or (4,7) on the 68-key board | **Tested on the keyboard** (Mac 100-key) |

## The copy in the vial-qmk fork

`vial/keyboards/lofree` in this repository is the original. The [`lofree-flow2` branch of eric435/vial-qmk](https://github.com/eric435/vial-qmk/tree/lofree-flow2) holds a copy in QMK's own layout. Change the source here first, then carry the change over to the fork. With the fork checked out in `./vial-qmk-fork` (git-ignored), on that branch and up to date:

```bash
python3 tools/compare_fork.py
```

It exits 0 if the two match. Comments, formatting and the few differences listed in the script are allowed. It doesn't check the readmes, which differ on purpose: the fork's has its own status table, to be updated by hand whenever a board is confirmed.

Don't copy the fork's formatting back here just to make the files identical: any edit under `vial/keyboards/lofree/flow2` changes `BUILD_ID`.

## Checks before flashing anything new

The image's size must stay at or below 65,536 bytes: `flow2.py flash` refuses larger images, because `restore` writes back only 64 KiB.

### Static comparison against the last tested build

```bash
python3 tools/compare_images.py OLD.elf NEW.elf
```

For each function on the DFU-critical list (the ways into the bootloader, the fault and hang handlers, the black box, the hooks the keyboard code overrides, and the sleep entry) it says **identical**, **address-only** (same instructions once every address is replaced by symbol + offset) or **DIFFERS** (with a diff). Then it lists every call to `deep_sleep` / `sleep_stop` and every `wfi`, and checks three things in the new image: `deep_sleep` has exactly one caller, the only `wfi` are in `sleep_stop` and ChibiOS's idle thread, and the image is at most 65,536 bytes. It exits 0 only if there is nothing for a person to read; a 1 means "read this", not "bad": an intended DIFFERS is fine once it is explained. Pass function names after the two files to compare others. Why this is the gate, and what to do with a DIFFERS: [SAFETY.md](SAFETY.md).

Keep the `.elf` of every image you flash; it is the baseline for the next comparison.

**Your baseline.** For a Mac 100-key board: build `mac_100` from an unchanged checkout of this repository at tag `v0.2.0` with Arm GNU Toolchain 15.3.Rel2. If the hash is the tested one, its `.elf` is the `.elf` of the image proven on the keyboard, and the baseline for anything you change. With another toolchain the hash differs: take the tested `.elf` from the project's releases as the baseline instead (check it against the release's `SHA256SUMS`), and expect address-only differences from the compiler on top of your own. For the Windows-layout boards nothing is proven on their hardware yet.

Example, the touch listen-only image (`TOUCH_MODE=1`) against the tested `TOUCH_MODE=3` image: on the list as it then was (22 functions; two were added since) 7 identical, 15 address-only, 0 DIFFERS; one call to `deep_sleep` (from `housekeeping_task_kb`), one `wfi` in `sleep_stop` besides ChibiOS's idle thread. Given every function the two images share (939), only 10 differ, all in the touch driver (`touch.c` and its `encoder_driver_task`), as intended. Since both modes are built from the same files, they also share one `BUILD_ID`, so switching `TOUCH_MODE` alone should keep the Vial keymap (not tried).

### Quick emulator check

```bash
python3 -m venv .venv && .venv/bin/pip install -r tools/requirements.txt
.venv/bin/python tools/emulate_vial.py      # about 15 s
```

It boots the image from reset in Unicorn and checks: it reaches the main loop; each of 95 keys sends the code in **stock's** keymap at **stock's** matrix position (read from your dump, `firmware/stock/flow2_full.bin`, so it is independent of this source; the table addresses in the script are those of the Mac board's stock `3075b0fa…`, so it runs on `mac_100` builds only and stops on any other image or dump; if your dump has another name, pass image, `.elf` and dump as three arguments); settings stay off stock's SPI flash block; Vial answers; and each route into DFU (Fn + Left Shift + Esc, the 2 s hatch but not at 1.9 s and not for Esc alone, the hang timer, all four fault vectors, Esc held at start) ends in the ROM bootloader. Expected: `ALL PASS`.

What it **cannot** test: real USB, the radio, the touch bar, interrupt timing, and deep sleep (the emulator steps over `wfi`; it cannot model the chip's STOP mode). Those are covered by the static comparison, staged hardware tests and the black box. Earlier, longer emulators for radio, lights and sleep were dropped from this project: they were slow and, for sleep, passed builds that failed on the keyboard ([LESSONS.md](LESSONS.md)).
