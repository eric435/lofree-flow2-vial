# Vial for the Lofree Flow 2

An unofficial QMK/Vial firmware for the **Lofree Flow 2**, with Bluetooth and 2.4 GHz kept working. It is tested on the full-size Mac-layout board (100 keys, model OE926, USB `388d:0027`); the Mac-layout 84-key board and the Windows-layout boards (100, 84 and 68 keys) are **built but not yet on a keyboard**: [docs/VARIANTS.md](docs/VARIANTS.md). [Testers are welcome](docs/TESTING.md) for every Flow 2, Mac or Windows layout; the first stage only reads the keyboard. Remap every key, the touch bar and the layers in [Vial](https://get.vial.today) instead of Lofree's VIA keymap.

It is a from-source keyboard port, not a fork of Vial: the keyboard's folder is built against an unmodified [vial-qmk](https://github.com/vial-kb/vial-qmk) at a fixed commit. The same keyboard source is also in a vial-qmk checkout, on the [`lofree-flow2` branch of eric435/vial-qmk](https://github.com/eric435/vial-qmk/tree/lofree-flow2); build, flash and report issues from this repository. Where it behaves differently from stock QMK or Vial is listed in [docs/UPSTREAM-DIFFERENCES.md](docs/UPSTREAM-DIFFERENCES.md). No Lofree code or binary is in this repository or in the image. The hardware facts it needs (pins, keymaps, radio protocol, touch bar protocol, sleep sequence) were read from the stock firmware's disassembly; see [docs/STOCK-NOTES.md](docs/STOCK-NOTES.md).

> Not affiliated with Lofree. You use this at your own risk. It has been tested on **one** keyboard. Back up your stock firmware first; `flow2.py restore` writes it back.

## Status

**Tested image: [v0.2.0](https://github.com/eric435/lofree-flow2-vial/releases/tag/v0.2.0)**, what `./build.sh mac_100` gives from this source with Arm GNU Toolchain 15.3.Rel2: 64,000 bytes, SHA-256 `caed9fa4d0c0defe274d0991e8d66e273b63ab39408b43d2e5d0750ff16bd78c`. The owner flashed and tested it on the Mac-layout 100-key board on 2026-12-18; the "Sleep now" key works; which of the other checks were gone through again was not written down. It is v0.1.0 plus the "Sleep now" key ([what changed](docs/VARIANTS.md#the-sleep-now-key-compared-with-v010)).

The image before it, with a record of each check: what `./build.sh mac_100` gives from the source at the tag [v0.1.0](https://github.com/eric435/lofree-flow2-vial/releases/tag/v0.1.0) with Arm GNU Toolchain 15.3.Rel2: 63,744 bytes, SHA-256 `ea482343e1dabedf9b74dfcb27eeef9071de9ff20a7cecffc3512609e0deaa5b`, flashed on the Mac-layout 100-key board on 2026-12-16. With this image, that day: every key, both DFU shortcuts, Esc held at start, the time limit on the cable wait, Vial (found, unlocked), touch bar slides (volume, Fn: brightness), backlight keys and Caps Lock light, Bluetooth 1 after the settings were erased, idle sleep after 60 s woken by Space, and the status page (black box: one sleep, no hang, no fault; touch bar: no bad frames). The rest of the first row (2.4 GHz, Bluetooth pairing and 2–3, low-battery sleep, the touch bar's tap and on/off key, the battery and radio lights) was confirmed the day before with an earlier build (`93df542d…`, not kept) and **not gone through again** with this image; that code is unchanged since. The three Windows-layout images have not been on any keyboard.

Each tested image and its `.elf` (the baseline for `tools/compare_images.py`) are attached to the project's releases as `flow2_mac_100_touch3_vial.bin` and `.elf`, with a `SHA256SUMS` file, for anyone whose toolchain gives other bytes. A built image is distributed under GPL-3.0 ([Licence](#licence)); its source is this repository at the release's tag.

| | |
|---|---|
| **Confirmed on the keyboard** (2026-12-15 and -16; "Sleep now" 2026-12-18) | All 100 keys. Vial remapping over USB. Bluetooth 1–3 (pairing included) and 2.4 GHz through the radio module. Key backlight, Caps/Num Lock, battery and radio lights. Both DFU shortcuts (Fn + Left Shift + Esc, and Esc + Left Shift held 2 s) with the cable in. On wireless without the cable a shortcut waits for the cable with the radio light on, and after 1 min 34 s enters DFU mode anyway, which shows up when the cable goes in and the slider to wired. Esc held while plugging the cable in (slider on wired) enters DFU mode. Idle deep sleep after 60 s on wireless, woken by a key. The Vial key "Sleep now" (new in v0.2.0; on no key until you assign it). Low-battery sleep (≤ 3 % and 10 s idle; tested with the test switch), woken by the cable. Touch bar: slides as a Vial knob, tap as a key, on/off key. Fn + Left Shift + Backspace erases the stored settings. Fn + Left / Right changes the backlight mode |
| **Built, not yet confirmed** | Added after the 2026-12-15 tests and not tried on the keyboard since: stock's remaining shortcuts (F4 Cmd + Space, Fn + Del lock screen, Fn + H F11, Fn + Space touch bar on/off, Fn + Tab swapping F keys and media keys, Fn + Left Shift + 2 radio command 62), and the Vial keys "Light time" and "Sleep time" (press, type seconds, Enter; three backlight flashes = saved). Pairing-timeout sleep. A touch on the bar postponing idle sleep. Pairing a new 2.4 GHz dongle. Vial macros, tap dance, combos, key overrides and QMK settings, each on its own. DFU routes 4 and 5 (hang timer, CPU fault): tested in the emulator only |
| **Built, never on a keyboard** | The three Windows-layout variants `win_100`, `win_84`, `win_68` (matrix and keymap read from Lofree's v14 update images), and `mac_84`, [predicted](docs/VARIANTS.md#the-mac-84-key-board-predicted) without a firmware image: `flow2.py` writes it only to a board that matches the prediction |
| **Not done** | Sleep current and battery life. Stock's 10 s reconnect-timeout sleep. Modifier touch layers (Ctrl/Option/Cmd + slide). Bringing over a stock VIA keymap. Vial over the 2.4 GHz dongle (use the cable) |

**Known issues**

- **The key that wakes the keyboard from sleep is lost** unless it is still held when the keyboard has restarted and reconnected. Every wake restarts the chip by design ([docs/SLEEP.md](docs/SLEEP.md)).
- **Every new build resets the keymap saved in Vial** (its `BUILD_ID` changes with the source). Save your layout in Vial before flashing and load it after.
- **DFU mode and the status page need the slider on wired and the cable in.** With the slider on wireless the keyboard is not on USB at all.
- **On wired without the cable the keyboard is off** (measured: unplugging on wired cuts the chip's power). Use wireless on battery.
- **Either DFU shortcut pressed on wireless without the cable freezes the keyboard** with the radio light on until the cable goes in: DFU mode can only be seen on USB, so the firmware waits for the cable. After about a minute and a half without it (1 min 34 s measured) the keyboard enters DFU mode anyway and all lights go out; it looks dead. Plug the cable in and slide to wired, then flash or `wb32-dfu-updater_cli --reset`.
- **A Vial macro that runs longer than 10 s restarts the keyboard**, or with the cable in puts it into DFU mode (leave it with `wb32-dfu-updater_cli --reset`): the hang timer can't tell a long macro from a hang. Seen in the code, not tried.
- **QMK's output and Bluetooth keycodes (`OU_*`, `BT_*`) do nothing.** The slider picks wired or wireless; the keys BT 1–3 and 2.4G (Vial, User tab) pick the device.
- **1,536 to 2,048 bytes of room are left** below 64 KiB, the size `flow2.py` accepts, depending on the variant.

## Hardware in one paragraph

Westberry WB32FQ95 (Cortex-M3, 72 MHz) with its DFU bootloader in mask ROM; a 6 × 18 key matrix (6 × 15 on the 84-key boards, 5 × 15 on the 68-key one); a Freqchip FR8003A radio module on UART3 that does both Bluetooth and 2.4 GHz; a separate touch bar chip on UART1; settings on an SPI flash chip; a three-way slider (wired / wireless / off). Details: [docs/HARDWARE.md](docs/HARDWARE.md).

## Install without building

For the **Mac-layout 100-key board**, the only one tested. One tool to install, one command to run:

```bash
brew install wb32-dfu-updater_cli
```

```bash
python3 flow2.py
```

It downloads the tested image and checks its hash, checks that the keyboard is the right one, backs up Lofree's firmware to `firmware/stock/`, and then lets you choose: a test run, Vial, or quit. The same command goes back to Lofree's firmware. **Read [docs/INSTALL.md](docs/INSTALL.md) first:** it has the steps, the checks to do afterwards and the way back.

**QMK Toolbox instead?** [`.hex` files](https://github.com/eric435/lofree-flow2-vial/releases/tag/v0.2.0-toolbox) for all five boards. The Mac 100-key one is the tested image and has been flashed this way; the other four are **experimental and have never run on a keyboard**, and the Mac 84-key one is only for a keyboard that `flow2.py` says `MATCHES`. Toolbox makes no backup and doesn't check the model, so read that page first.

## Quick start: build it yourself

macOS commands. **Only macOS has been used.** Linux should work with the same tools, but needs more than a package manager gives you; Windows has not been tried (the scripts are POSIX `sh`). See [docs/BUILDING.md](docs/BUILDING.md#linux-and-windows).

**1. Install the tools.**

```bash
brew install wb32-dfu-updater_cli
brew install --cask gcc-arm-embedded
```

You also need `git`, `make` and Python 3.9 or later. The cask installs the newest Arm GNU Toolchain; the hashes in [docs/VARIANTS.md](docs/VARIANTS.md#builds) need **15.3.Rel2** exactly ([docs/BUILDING.md](docs/BUILDING.md#tools)).

**2. Back up your stock firmware.** Slider on **wired**, cable straight into the computer (no hub). Press **Fn + Left Shift + Esc**: the keyboard stops typing and is in DFU mode.

```bash
python3 flow2.py backup
```

It reads the flash twice, compares, and identifies it. Continue if it says `KNOWN: STOCK` and `BOARD: mac_100`. With another `BOARD:` line, or none, read [docs/FLASHING.md](docs/FLASHING.md#2-identify) first: the other variants are untested. Copy `firmware/stock/flow2_full.bin` somewhere that is not this computer. Restart the keyboard with `wb32-dfu-updater_cli --reset`.

**3. Set up vial-qmk** (once; about 700 MB):

```bash
./setup.sh
```

**4. Build and check the hash.**

```bash
./build.sh mac_100
```

Use the variant that `backup` named. Compare the hash it prints with the one for your variant in [docs/VARIANTS.md](docs/VARIANTS.md). A different hash means a different source or toolchain: see [docs/BUILDING.md](docs/BUILDING.md) before you flash it.

The `mac_100` hash there is the tested image's, v0.2.0. If the source has changed since, build from the tag instead (`git checkout v0.2.0`) or take the image from the release.

**5. Prove the write path** with your own stock firmware (DFU mode again):

```bash
python3 flow2.py restore --stock firmware/stock/flow2_full.bin
```

**6. Flash.** DFU mode again (Fn + Left Shift + Esc, slider on wired, cable in):

```bash
python3 flow2.py flash firmware/builds/flow2_mac_100_touch3_vial.bin --stock firmware/stock/flow2_full.bin
```

It refuses an image built for another board than your dump's, and it reads the keyboard that is plugged in and refuses if that is another board again. It shows the image's hash and the changed ranges, asks you to type `flash`, writes, reads back, and restarts the keyboard only if the readback matches.

If the hash you built is the tested one above, `flow2.py` says `known as  VIAL … tested on a keyboard`. With any other hash (another toolchain, changed source, a Windows-layout board) it says `not a known image (untested)`: that image has not run on any keyboard. Either way, do checks 1 to 3 below straight after flashing, before anything else.

**7. Check, in this order** (cable in, slider on wired):

1. Every key types.
2. **Fn + Left Shift + Esc** enters DFU mode: `wb32-dfu-updater_cli --list` finds it. Leave DFU mode with `wb32-dfu-updater_cli --reset`.
3. **Esc + Left Shift held 2 s** enters DFU mode too. `--reset` again.
4. Open Vial: the keyboard shows up, with a knob (the touch bar) right of the keys. Unlock it with Esc + Enter when Vial asks.
5. Unplug, slider on wireless, Fn + 1 (hold 3 s to pair): typing works over Bluetooth.

More checks (sleep, touch bar): [docs/FLASHING.md](docs/FLASHING.md#after-flashing).

## If something goes wrong

| What you see | Do this |
|---|---|
| A write stopped half-way (computer slept or crashed, no `readback matches` line) | **Don't unplug the cable, don't move the slider, don't restart the keyboard.** It is still in DFU mode: run the same command again, or `restore`. On wired, pulling the cable cuts the power, and a half-written image would start when it goes back in |
| Keys do nothing on wireless | Plug the cable in and slide to wired. `wb32-dfu-updater_cli --list` finds it: it was waiting in DFU mode, `--reset`. Still nothing: next row |
| Nothing works at all (and no write was interrupted) | Cut the power: slider on **wired** and unplug the cable (or slider to **off** with the cable out), wait 10 s, cable back in, slider on wired |
| It types but you need stock back | Fn + Left Shift + Esc (or Esc + Left Shift held 2 s), then `python3 flow2.py restore --stock firmware/stock/flow2_full.bin` |
| No shortcut reaches DFU | Slider on wired, cable out, wait 10 s. Hold Esc, plug the cable in, keep Esc down 2 s. Confirmed on the keyboard. It also erases the Vial settings |
| `the readback does NOT match` | Leave it plugged in, in DFU mode. Run the same command again, or `restore` |

Never use `wb32-dfu-updater_cli -t` / `--toolbox-mode`: it can erase the whole flash. Full table: [docs/FLASHING.md](docs/FLASHING.md#when-something-goes-wrong).

## Using it

The keys below are the Mac 100-key board's. The Windows-layout boards follow their own stock keymap ([docs/VARIANTS.md](docs/VARIANTS.md#the-windows-layout-keymap)): on the 68-key board, for one, Bluetooth 1–3 and 2.4 GHz are Fn + Q / W / E / R and the backlight is Fn + 5 / 6.

- **Slider:** wired, wireless (the last device used), off.
- **Fn + 1 / 2 / 3:** Bluetooth 1–3. **Fn + 4:** 2.4 GHz. Hold 3 s to pair. They do nothing when wired, as on stock.
- **Touch bar:** slide = volume (Fn: brightness), tap = nothing until you set it. In Vial it is the knob: the arrows are the slides, the key between them is the tap. The **Touch bar** key (Vial, User tab) turns it off and on. See [docs/TOUCHBAR.md](docs/TOUCHBAR.md).
- **Lights:** F5/F6 brightness, Fn + Left/Right backlight mode (off, steady, breathing).
- **Erase Vial settings:** Fn + Left Shift + Backspace, as on stock.
- **Status page:** [tools/radio_status.html](tools/radio_status.html) in Chrome (Vial closed, cable in, slider on wired) shows the radio link, battery, the black box of the last restart and sleep, and touch bar counters.

## Documentation

| | |
|---|---|
| [docs/INSTALL.md](docs/INSTALL.md) | Install the tested image without building (Mac 100-key board) |
| [docs/VARIANTS.md](docs/VARIANTS.md) | The five boards, what is tested on which, adding a board |
| [docs/TESTING.md](docs/TESTING.md) | For testers of any Flow 2: what to run, check and report |
| [docs/HARDWARE.md](docs/HARDWARE.md) | Chip, pins, matrix, slider, power, lights |
| [docs/BUILDING.md](docs/BUILDING.md) | Setup, build, reproducible hashes, `TOUCH_MODE`, the checks |
| [docs/FLASHING.md](docs/FLASHING.md) | Back up, flash, check, go back to stock, recovery |
| [docs/WIRELESS.md](docs/WIRELESS.md) | The radio module's serial protocol |
| [docs/SLEEP.md](docs/SLEEP.md) | Deep sleep, the black box, and how to test sleep |
| [docs/TOUCHBAR.md](docs/TOUCHBAR.md) | Touch bar protocol, driver, Vial mapping |
| [docs/SAFETY.md](docs/SAFETY.md) | How this stays recoverable, and how to add a feature safely |
| [docs/UPSTREAM-DIFFERENCES.md](docs/UPSTREAM-DIFFERENCES.md) | Everything that differs from stock QMK and Vial |
| [docs/LESSONS.md](docs/LESSONS.md) | What went wrong on the way, and what worked |
| [docs/STOCK-NOTES.md](docs/STOCK-NOTES.md) | Stock firmware addresses used as the map |
| [AGENTS.md](AGENTS.md) | Rules for a coding agent helping you |

## Files

| Path | What |
|---|---|
| `vial/keyboards/lofree/flow2/` | The keyboard: shared QMK/Vial source, and one folder per variant (`mac_100`, `mac_84`, `win_100`, `win_84`, `win_68`) |
| `tools/gen_variant.py` | Make a variant's folder (matrix, keymap) from a stock image |
| `setup.sh`, `build.sh` | Fetch vial-qmk at the tested commit; build the image |
| `flow2.py` | Install the released image; back up, identify, flash and restore, with readback |
| `tools/radio_status.html` | Status page over USB (WebHID) |
| `tools/compare_images.py` | Static comparison of two builds, function by function |
| `tools/compare_fork.py` | Check that the vial-qmk fork's copy of the keyboard source matches this one |
| `tools/make_hex.py` | Make `.hex` files for QMK Toolbox from the builds |
| `tools/emulate_vial.py` | 15-second boot, key and DFU-route check in an emulator |
| `firmware/` | Your dumps and builds; git ignores it |
| `personal/` | Your own files (cheat sheets, saved layouts); git ignores it |

**Related work:** a separate project patches the *stock* firmware in place (a per-key debounce, a fix for a doubled first letter, the touch bar as VIA keys) for people who want to keep Lofree's firmware. None of that is needed here: this port uses QMK's own per-key debounce (`asym_eager_defer_pk`, 5 ms) and a 30 µs column delay.

## Licence

The keyboard source under `vial/` is **GPL-2.0-or-later** (every C source, header and `rules.mk` carries the SPDX line; the JSON and readme files there are under the same licence), as QMK requires. See [LICENSE](LICENSE). A built image also contains ChibiOS/RT (GPL-3.0) and Apache-2.0 parts (ChibiOS's HAL, Westberry's WB32 port), so an image you pass on is distributed under **GPL-3.0**, with its source. The two regulator sequences in `sleep.c` are taken from ChibiOS-Contrib's WB32 demo (Westberry Technology, Apache-2.0). The scripts, tools and docs are **MIT** ([LICENSE-MIT](LICENSE-MIT)). None of this covers Lofree's firmware, which is not included.
