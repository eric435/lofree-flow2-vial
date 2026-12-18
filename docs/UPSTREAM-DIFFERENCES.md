# Differences from upstream QMK and Vial

This project is not a fork of QMK or Vial. It is a keyboard port (`vial/keyboards/lofree/flow2`) built out of tree against an unmodified [vial-qmk](https://github.com/vial-kb/vial-qmk) at commit `dd43959ae5c08d8a28d38a1acf7b04e86b14a344`, plus scripts to build and flash it. It has not been proposed to vial-qmk or QMK.

This page lists everything that behaves differently from what a QMK or Vial user would expect. **Add to it with every change that departs from upstream.** What is confirmed on a keyboard and what is only built is in the [README's status table](../README.md#status), not here.

## Changed in the vial-qmk checkout

| What | Upstream | Here |
|---|---|---|
| `util/build_id.py` | A random `BUILD_ID` per build. Vial resets the saved keymap when it changes | `build.sh` overwrites the file with an ID derived from the source ([BUILDING.md](BUILDING.md#reproducible-builds-and-build_id)). The file stays overwritten: another keyboard built in that checkout afterwards gets the same fixed ID |
| `keyboards/lofree` | Not in vial-qmk | Copied in by `build.sh` on every build |

No other upstream file is changed.

## Not in QMK or Vial at all

| Feature | Where | Notes |
|---|---|---|
| **Black box** | `blackbox.c` | About 100 bytes of RAM in a section the start-up code doesn't clear (`.ram0.blackbox`, a ChibiOS linker feature). Records why the firmware last restarted itself (hang, fault, sleep wake), how far the last sleep got, and the reset flags. Survives a reset, lost on a power cut. Read over raw HID ([SLEEP.md](SLEEP.md#black-box)) |
| Hang timer | `flow2.c`, `hang_check` | A ChibiOS timer, not the hardware watchdog. If the main loop stops for 10 s: DFU mode with the cable in, else a restart. A Vial macro longer than 10 s trips it |
| Fault handlers | `flow2.c` | HardFault, MemManage, BusFault and UsageFault go to DFU mode (cable in) or restart. ChibiOS's default stops for good |
| Esc + Left Shift held 2 s | `flow2.c`, `matrix_scan_kb` | DFU mode, read from the raw matrix. Works whatever the Vial keymap says, and can't be remapped away or turned off |
| Deep sleep | `sleep.c` | The chip's STOP mode, on battery in wireless mode. Every wake restarts the chip; the key that woke it is lost ([SLEEP.md](SLEEP.md)) |
| Radio driver | `radio.c` | The FR8003A module on UART3, for Bluetooth and 2.4 GHz, through QMK's `BLUETOOTH_DRIVER = custom` hooks ([WIRELESS.md](WIRELESS.md)) |
| Touch bar driver | `touch.c` | A separate chip on UART1. Slides are encoder 0 (`ENCODER_DRIVER = custom`, no pins); a tap is a key press at a matrix position that has no switch ([TOUCHBAR.md](TOUCHBAR.md)) |
| Settings keys | `settings.c` | "Light time" and "Sleep time": press, type seconds, Enter; digits and Enter are swallowed meanwhile. "Sleep now" starts the idle sleep without the wait (`flow2.c`; [SLEEP.md](SLEEP.md#the-sleep-now-key)); it is not QMK's `KC_SLEP`, which puts the computer to sleep. "Fn swap" swaps F1–F12 with twelve media keycodes **by keycode, wherever they are in the keymap** |
| Status page | `tools/radio_status.html` | WebHID page that reads the raw HID commands below |

## QMK behaviour that is replaced

| QMK | Here |
|---|---|
| `bootloader_jump` resets into DFU mode at once | Without the cable it switches the radio light on and waits, interrupts off, until the cable is in (DFU mode can only be seen on USB) or about a minute and a half has passed (1 min 34 s measured); the keyboard is frozen meanwhile. This can only happen on wireless: on wired without the cable the keyboard has no power. This applies to `QK_BOOT`, Vial's "reboot to bootloader", the hatch above and bootmagic. The magic word in the last word of RAM is upstream's own mechanism |
| Bootmagic: Esc held at start = DFU mode, settings erased | Only with the cable in, and not on the restart after a sleep wake unless the cable woke it |
| USB-suspend wait loop | Its own loop, in wired mode only, which also watches the slider |
| Backlight off on USB suspend, on again at wake | `NO_SUSPEND_POWER_DOWN`; `lights.c` decides (idle timer, slider) |
| Output and Bluetooth-profile keycodes (`OU_*`, `BT_*`) | **Swallowed: they do nothing.** The slider picks wired or wireless; the custom keys BT 1–3 and 2.4G pick the device |
| The output choice is saved in the EEPROM | Set from the slider at every start, never saved |
| The eeconfig "user" word is for keymap code | The keyboard code uses it for the sleep and light times and the Fn swap. The "kb" word holds the radio device. A keymap that uses the user word would collide |
| Reset flags stay in `RCC->RSTSTAT` | Read and cleared at start (kept in the black box) |
| Raw HID goes to the active transport | Always over USB. Vial works only with the cable, also when the slider is on wireless |

## Settings that differ from the defaults

| Setting | Default | Here |
|---|---|---|
| Debounce | `sym_defer_g`, 5 ms | `asym_eager_defer_pk`, 5 ms |
| Dynamic keymap layers | 4 | 6 |
| EEPROM | Wear levelling on SPI flash, block 0 (other WB32 boards) | Block 1, 8 KiB; block 0 holds stock's settings and is left alone |
| `ENCODER_MAP_KEY_DELAY` | 10 ms in Vial | 5 ms |
| `CORTEX_ENABLE_WFI_IDLE` | Off | On, as stock |
| Touch bar stage | n/a | The `TOUCH_MODE` environment variable. Both `rules.mk` and `build.sh` default to 3 (slides and taps reach the keymap); 1 and 2 are the earlier bring-up stages |

## Vial and VIA protocol

- The `default` keymaps (no VIA, no Vial) build, but have never been on a keyboard and have no status page.
- One Vial UID per variant, each random. `VIAL_INSECURE` is off. Unlock: Esc + Enter.
- Twelve custom keycodes (Vial's User tab), the same on every variant.
- Extra raw HID commands, sent as VIA "get keyboard value" (`02`) with ids neither VIA nor Vial uses: `02 F2` status, `02 F3 00`–`03` black box, `02 F4 nn` low-battery test switch, `02 F5` touch bar counters. They answer without Vial's unlock, and `02 F4` changes state although it is a "get". None reads or sends keys.

## USB identity

The firmware uses Lofree's USB vendor ID `388d` and the stock product IDs (`0027`, `0028`, `0003`, `0002`, `0001`), with the manufacturer string "Lofree" and device version 0.1.0. QMK asks community ports not to reuse a vendor's IDs. Here they are kept on purpose: `flow2.py` tells the boards apart by the product ID, in stock dumps and in this project's images alike. The cost: software that matches on the IDs (Lofree's own tools, a VIA definition for the stock keyboard) may take the keyboard for one running stock firmware. What those do with it has not been tried. Vial's serial number (`vial:f64c2b3c`) is what tells this firmware from stock.

## Building and flashing

| Upstream | Here |
|---|---|
| `qmk setup`, all submodules | `setup.sh`: the pinned commit, four shallow submodules, a venv inside the checkout |
| `qmk compile` | `build.sh`: derived `BUILD_ID`, `SOURCE_DATE_EPOCH=0`, `SKIP_GIT`, `SKIP_VERSION`; the image padded to 256-byte pages; at most 64 KiB |
| `qmk flash`, `make …:flash` | `flow2.py flash`: backup first, board check against the dump and the keyboard, readback before restart. The upstream commands still work, because the bootloader is `wb32-dfu`, and skip all of that. **Don't use them** |

## Where the keymaps come from

The matrix pins and keymaps were read from Lofree's firmware: the Mac board's from the owner's dump, the Windows boards' from Lofree's update images by `tools/gen_variant.py`. No Lofree code is included. The two regulator sequences in `sleep.c` are from ChibiOS-Contrib's WB32 demo (Westberry Technology, Apache-2.0); stock uses the same ones.
