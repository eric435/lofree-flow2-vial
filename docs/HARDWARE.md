# Hardware

The full-size Lofree Flow 2 (100 keys, model OE926). Pins and behaviour were read from the stock firmware (first-64-KiB SHA-256 `3075b0fa…e39e9`; addresses in [STOCK-NOTES.md](STOCK-NOTES.md)) and checked on one keyboard. Nothing here comes from a schematic: the board has not been opened.

**The pins below are the Mac 100-key board's.** The Mac 84-key board (`388d:0028`) is assumed to have `win_84`'s pins; nobody has read them ([VARIANTS.md](VARIANTS.md#the-mac-84-key-board-predicted)). The Windows-layout boards were read from Lofree's v14 update images and never run ([VARIANTS.md](VARIANTS.md)): `win_100` has the same matrix pins and USB `388d:0003`; `win_84` has the first 15 columns only (C0 to B15) and `388d:0002`; `win_68` has those 15 columns, the rows A1–A4 and C13 (5 rows, no A0) and `388d:0001`. Everything else (slider, cable line, radio, touch bar, lights, SPI flash) is assumed to be the same on all five.

## Chips

| Part | What |
|---|---|
| MCU | Westberry **WB32FQ95**, Cortex-M3 at 72 MHz (12 MHz crystal × 12 ÷ 2). Its ROM bootloader (v0.4, chip ID `0x3A50E980`) reports 256 KiB flash and 36 KiB RAM; stock is linked for 128 KiB / 28 KiB |
| Bootloader | DFU, in **mask ROM** at `0x1FFFE000`. A flash write cannot change it |
| USB | `388d:0027`, full speed, 1 ms polling |
| Radio | Freqchip **FR8003A** module on UART3: Bluetooth and 2.4 GHz both. Its own firmware (0.2.8 reported over Bluetooth) is separate and left alone. [WIRELESS.md](WIRELESS.md) |
| Touch bar | Its own chip on UART1, sends finger positions 1–50. [TOUCHBAR.md](TOUCHBAR.md) |
| Settings | SPI flash chip (size not read) |

## Pins

| What | Pins | Notes |
|---|---|---|
| Matrix columns (driven low) | C0 C1 C2 C3 A5 C4 C5 B0 B1 B10 B11 B12 B13 B14 B15 C6 C7 A15 | QMK `ROW2COL`: each column is pulled low and the rows read |
| Matrix rows (input, pull-up) | A0 A1 A2 A3 A4 C13 | Also the wake lines for keys (EXTI 0–4, 13) |
| SPI flash | B3 SCK, B4 MISO, B5 MOSI, C12 select | QSPI peripheral used as SPI |
| Radio UART3 | C10 TX, C11 RX, AF7, 115200 baud | C11 is also the radio's wake line (EXTI 11) |
| Touch bar UART1 | A9 TX, A10 RX, AF7, 9600 baud | |
| Slider | B9, C14 | Table below. Wake lines EXTI 9, 14 |
| Cable present | C15, high = USB power | Wake line EXTI 15 |
| Charging | D2, low = charging | |
| Key backlight | A6, A7, C8, always together | Dimmed by a timer interrupt (TIM3) every 15 µs, as stock |
| Battery-low light | A8 (TIM1 PWM) | |
| Charging light | B6 (TIM4 PWM) | |
| Radio light | B7 | |
| Caps Lock, Num Lock lights | B8, C9 | |

**Matrix:** 6 rows × 18 columns (6 × 15 on the 84-key boards, 5 × 15 on the 68-key one). The bottom row's column 7, (5,7) or (4,7) on the 68-key board, has no switch; this build uses it for the touch bar tap. After each column the firmware waits 30 µs (`MATRIX_IO_DELAY`, QMK's default) for the line to rise through its weak pull-up; stock waited 2 µs, which allowed one-scan misreads. Debounce is QMK's per-key `asym_eager_defer_pk`, 5 ms.

**Settings:** stock keeps its settings in the first 64 KiB block of the SPI flash. This build keeps Vial's (8 KiB wear-levelling area) in the second block, so stock's settings should survive a trip to Vial and back. That assumes a chip of at least 128 KiB; stock's code assumes 512 KiB, but its ID has not been read.

## Slider and power

| B9 | C14 | Position |
|---|---|---|
| 1 | 1 | Wireless: the last wireless device used (Bluetooth 1–3 or 2.4 GHz; Fn + 1–4 picks, the choice is saved) |
| 1 | 0 | Wired |
| 0 | 1 | Off |
| 0 | 0 | Between positions (ignored) |

Measured on the keyboard (2026-12-15):

- **Off without the cable cuts the main chip's power.** After off, unplug, 10 s, replug, the chip reported a power-on reset and its uptime started from 0. This is the firmware-independent recovery: whatever the firmware does, off + unplug + 10 s restarts it from scratch.
- **Off with the cable in:** the chip keeps running from USB; this build turns the lights off and tells the radio to stop.
- **Wireless: the keyboard is not on USB at all**, cable or not. DFU mode and the status page need the slider on wired with the cable in. (Why the slider gates USB is not known. Once DFU mode has started the slider can be moved.)
- **Wired without the cable also has no power** (2026-12-16): after unplugging on wired, no DFU shortcut did anything, and after plugging in again the chip reported a power-on reset with its uptime starting from 0. How quickly the power goes after unplugging wasn't measured.
- **On wireless it runs from its battery,** cable or not; unplugging there doesn't restart it.
- **The ROM bootloader, entered on wireless without the cable, shows up on USB** once the cable is in and the slider on wired (2026-12-16).
- **Reset flags after a wake from deep sleep** read `0x29`: low-power + software + reset pin.

## Lights

Pins, patterns and timing were traced in the stock code and reproduced in [`lights.c`](../vial/keyboards/lofree/flow2/lights.c). The colours, and which keys each backlight pin lights, aren't known.

| Light | Shows |
|---|---|
| Key backlight (A6, A7, C8) | On for 0, 11, 46, 122 or 253 of 256 steps (levels 0–4), 260 Hz. F5 / F6 change the level; Fn + Left / Right switch off, steady, breathing. Vial's lighting tab works too |
| Radio (B7) | Looking for the device: 250 ms blink. Pairing: 500 ms blink. Connected: on for 3 s. Also on, steady, while a DFU shortcut on battery waits for the cable |
| Charging (B6) | Fades while charging, steady when full |
| Battery low (A8) | On battery in wireless mode: fades at 20 % or less, blinks at 5 % or less |
| Caps Lock, Num Lock (B8, C9) | On or off |

They go out after 60 s without a key in wireless mode (the default; the *Light time* key changes it, 0 = they stay on until sleep; typing and saving a time is confirmed on the keyboard, the new timeout itself not yet), with the slider on off, and 3 s after the computer sleeps in wired mode; the charging light stays. Differences from stock: a saved "off" stays off after a restart (stock turns the backlight back on at level 2); breathing uses QMK's curve; the charging light also works with the slider on off.

## Interrupt priorities in this build

Lower number = more urgent. The hang timer (a ChibiOS virtual timer at the system tick, priority 8) must be able to interrupt everything that could hog the CPU, so: radio UART3 and touch UART1 at 12, the backlight timer TIM3 at 14 (it fires about 66,000 times a second). QMK's default would have put the backlight above the hang timer.

## Battery

The radio module measures the battery and reports it as `5C nn` (percent) when asked with `A6 53`; stock asks about once a second. This build counts a level only after two replies in a row, both 0–100, and uses the higher of the two. The charging state comes from C15 and D2 and is passed to the radio (`A6 64` charging, `65` unplugged, `66` full).
