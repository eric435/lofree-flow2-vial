# Status and details

What is tested, what isn't, and the known issues. The short version is in the [README](../README.md).

## Status

**Tested image: [v0.2.0](https://github.com/eric435/lofree-flow2-vial/releases/tag/v0.2.0)**, what `./build.sh mac_100` gives from this source with Arm GNU Toolchain 15.3.Rel2: 64,000 bytes, SHA-256 `caed9fa4d0c0defe274d0991e8d66e273b63ab39408b43d2e5d0750ff16bd78c`. The owner flashed and tested it on the Mac-layout 100-key board on 2026-12-18; the "Sleep now" key works; which of the other checks were gone through again was not written down. It is v0.1.0 plus the "Sleep now" key ([what changed](VARIANTS.md#the-sleep-now-key-compared-with-v010)).

The image before it, with a record of each check: what `./build.sh mac_100` gives from the source at the tag [v0.1.0](https://github.com/eric435/lofree-flow2-vial/releases/tag/v0.1.0) with Arm GNU Toolchain 15.3.Rel2: 63,744 bytes, SHA-256 `ea482343e1dabedf9b74dfcb27eeef9071de9ff20a7cecffc3512609e0deaa5b`, flashed on the Mac-layout 100-key board on 2026-12-16. With this image, that day: every key, both DFU shortcuts, Esc held at start, the time limit on the cable wait, Vial (found, unlocked), touch bar slides (volume, Fn: brightness), backlight keys and Caps Lock light, Bluetooth 1 after the settings were erased, idle sleep after 60 s woken by Space, and the status page (black box: one sleep, no hang, no fault; touch bar: no bad frames). The rest of the first row (2.4 GHz, Bluetooth pairing and 2–3, low-battery sleep, the touch bar's tap and on/off key, the battery and radio lights) was confirmed the day before with an earlier build (`93df542d…`, not kept) and **not gone through again** with this image; that code is unchanged since. The three Windows-layout images have not been on any keyboard.

Each tested image and its `.elf` (the baseline for `tools/compare_images.py`) are attached to the project's releases as `flow2_mac_100_touch3_vial.bin` and `.elf`, with a `SHA256SUMS` file, for anyone whose toolchain gives other bytes. A built image is distributed under GPL-3.0 ([Licence](#licence)); its source is this repository at the release's tag.

| | |
|---|---|
| **Confirmed on the keyboard** (2026-12-15 and -16; "Sleep now" 2026-12-18) | All 100 keys. Vial remapping over USB. Bluetooth 1–3 (pairing included) and 2.4 GHz through the radio module. Key backlight, Caps/Num Lock, battery and radio lights. Both DFU shortcuts (Fn + Left Shift + Esc, and Esc + Left Shift held 2 s) with the cable in. On wireless without the cable a shortcut waits for the cable with the radio light on, and after 1 min 34 s enters DFU mode anyway, which shows up when the cable goes in and the slider to wired. Esc held while plugging the cable in (slider on wired) enters DFU mode. Idle deep sleep after 60 s on wireless, woken by a key. The Vial key "Sleep now" (new in v0.2.0; on no key until you assign it). Low-battery sleep (≤ 3 % and 10 s idle; tested with the test switch), woken by the cable. Touch bar: slides as a Vial knob, tap as a key, on/off key. Fn + Left Shift + Backspace erases the stored settings. Fn + Left / Right changes the backlight mode. Reported and filmed by the owner on 2026-12-18: a Vial tap dance, and the "Light time" key taking a number (120) and saving it with three flashes |
| **Built, not yet confirmed** | Added after the 2026-12-15 tests and not tried on the keyboard since: stock's remaining shortcuts (F4 Cmd + Space, Fn + Del lock screen, Fn + H F11, Fn + Space touch bar on/off, Fn + Tab swapping F keys and media keys, Fn + Left Shift + 2 radio command 62), and the Vial key "Sleep time" (press, type seconds, Enter; three backlight flashes = saved). That the backlight really goes off after the time set with "Light time". Pairing-timeout sleep. A touch on the bar postponing idle sleep. Pairing a new 2.4 GHz dongle. Vial macros, combos, key overrides and QMK settings, each on its own. DFU routes 4 and 5 (hang timer, CPU fault): tested in the emulator only |
| **Built, never on a keyboard** | The three Windows-layout variants `win_100`, `win_84`, `win_68` (matrix and keymap read from Lofree's v14 update images), and `mac_84`, [predicted](VARIANTS.md#the-mac-84-key-board-predicted) without a firmware image: `flow2.py` writes it only to a board that matches the prediction |
| **Not done** | Sleep current and battery life. Stock's 10 s reconnect-timeout sleep. Modifier touch layers (Ctrl/Option/Cmd + slide). Bringing over a stock VIA keymap. Vial over the 2.4 GHz dongle (use the cable) |

## Known issues

- **The key that wakes the keyboard from sleep is lost** unless it is still held when the keyboard has restarted and reconnected. Every wake restarts the chip by design ([docs/SLEEP.md](SLEEP.md)).
- **Every new build resets the keymap saved in Vial** (its `BUILD_ID` changes with the source). Save your layout in Vial before flashing and load it after.
- **DFU mode and the status page need the slider on wired and the cable in.** With the slider on wireless the keyboard is not on USB at all.
- **On wired without the cable the keyboard is off** (measured: unplugging on wired cuts the chip's power). Use wireless on battery.
- **Either DFU shortcut pressed on wireless without the cable freezes the keyboard** with the radio light on until the cable goes in: DFU mode can only be seen on USB, so the firmware waits for the cable. After about a minute and a half without it (1 min 34 s measured) the keyboard enters DFU mode anyway and all lights go out; it looks dead. Plug the cable in and slide to wired, then flash or `wb32-dfu-updater_cli --reset`.
- **A Vial macro that runs longer than 10 s restarts the keyboard**, or with the cable in puts it into DFU mode (leave it with `wb32-dfu-updater_cli --reset`): the hang timer can't tell a long macro from a hang. Seen in the code, not tried.
- **QMK's output and Bluetooth keycodes (`OU_*`, `BT_*`) do nothing.** The slider picks wired or wireless; the keys BT 1–3 and 2.4G (Vial, User tab) pick the device.
- **1,536 to 2,048 bytes of room are left** below 64 KiB, the size `flow2.py` accepts, depending on the variant.

## Using it

The keys below are the Mac 100-key board's. The Windows-layout boards follow their own stock keymap ([docs/VARIANTS.md](VARIANTS.md#the-windows-layout-keymap)): on the 68-key board, for one, Bluetooth 1–3 and 2.4 GHz are Fn + Q / W / E / R and the backlight is Fn + 5 / 6.

- **Slider:** wired, wireless (the last device used), off.
- **Fn + 1 / 2 / 3:** Bluetooth 1–3. **Fn + 4:** 2.4 GHz. Hold 3 s to pair. They do nothing when wired, as on stock.
- **Touch bar:** slide = volume (Fn: brightness), tap = nothing until you set it. In Vial it is the knob: the arrows are the slides, the key between them is the tap. The **Touch bar** key (Vial, User tab) turns it off and on. See [docs/TOUCHBAR.md](TOUCHBAR.md).
- **Lights:** F5/F6 brightness, Fn + Left/Right backlight mode (off, steady, breathing).
- **Erase Vial settings:** Fn + Left Shift + Backspace, as on stock.
- **Status page:** [tools/radio_status.html](../tools/radio_status.html) in Chrome (Vial closed, cable in, slider on wired) shows the radio link, battery, the black box of the last restart and sleep, and touch bar counters.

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

The keyboard source under `vial/` is **GPL-2.0-or-later** (every C source, header and `rules.mk` carries the SPDX line; the JSON and readme files there are under the same licence), as QMK requires. See [LICENSE](../LICENSE). A built image also contains ChibiOS/RT (GPL-3.0) and Apache-2.0 parts (ChibiOS's HAL, Westberry's WB32 port), so an image you pass on is distributed under **GPL-3.0**, with its source. The two regulator sequences in `sleep.c` are taken from ChibiOS-Contrib's WB32 demo (Westberry Technology, Apache-2.0). The scripts, tools and docs are **MIT** ([LICENSE-MIT](../LICENSE-MIT)). None of this covers Lofree's firmware, which is not included.
