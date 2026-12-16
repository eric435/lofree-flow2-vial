# Notes on the stock firmware

The map this port was built from. **Every address applies to one stock firmware only:** the 100-key Flow 2 whose first 64 KiB have SHA-256 `3075b0fa60066ea0000c27b828c2796d2cba8600e3efd90039ab4c50c81e39e9` (`flow2.py identify` says `KNOWN: STOCK`). Another version has other addresses. No stock code is used in this build; the two regulator blobs in `sleep.c` are byte-identical to stock's, and they come from ChibiOS-Contrib's public WB32 demo.

Disassemble a dump with:

```bash
arm-none-eabi-objdump -D -b binary -m arm -M force-thumb --adjust-vma=0x08000000 firmware/stock/flow2_full.bin
```

## What it is

QMK on ChibiOS with the identifying strings removed. Signs: VIA raw HID on usage page `0xFF60` / usage `0x61`; QMK's report IDs (2 mouse, 3 system, 4 consumer, 6 NKRO); `QK_BOOT = 0x7C00`; `bootloader_jump` with `0xDEADBEEF`. All code and data sit below `0x0800F22C`; the rest of the first 64 KiB is zero.

## Memory map

| Address | What |
|---|---|
| `0x08000000` | Vector table: stack `0x20000400`, reset `0x080001B9` |
| `0x080000E0` | Reset handler: `.data` from `0x0800EC4C` to `0x20000C00–0x200011D4`, `.bss` to `0x200049EC` |
| `0x200049F0–0x20007000` | ChibiOS core heap (grows upwards only; pointer at `0x200045A8`) |
| `0x20006FFC` | The `0xDEADBEEF` "go to the bootloader" word |
| `0x1FFFE000` | ROM bootloader |
| `0x1FFFF204` | Chip unique ID (used in the radio identity check) |

## Hardware tables

| Address | What |
|---|---|
| `0x0800E6AC` | Column pins, 18 × `uint32` (port base + pin) |
| `0x0800E6F4` | Row pins, 6 × `uint32` |
| `0x0800E130` | Default keymap: 6 × 18 `uint16` per layer, 216 bytes per layer, 6 layers |
| `0x08007090` | Column-read routine (`ROW2COL`: pull a column low, read the rows) |
| `0x08006FFE` | `matrix_output_unselect_delay`: 144 cycles = 2 µs at 72 MHz (this build: 30 µs) |
| `0x0800BA20` | Clock init: HSE 12 MHz, PLL × 12 ÷ 2 = 72 MHz, 2 flash wait states |
| `0x08009344`, `0x08007780` | SPI flash (B3–B5, C12) |
| `0x0800E08C`, `0x080051F0`, `0x080041B8`, `0x0800569C` | Lights |
| `0x080036D6` | Slider (B9, C14), cable (C15), charging (D2) |
| `0x0800E7E7` | USB configuration descriptor: every endpoint `bInterval = 1` |

## QMK functions

| Address | Function |
|---|---|
| `0x08007244` | `main` |
| `0x08006BB8` | `keyboard_task` |
| `0x080069F8` | `matrix_task` (with a Lofree block at `0x08006A7E–0x08006AB2` that re-sends the previous key; it causes a doubled first letter for two keys in one row in the same scan) |
| `0x080071D8` | `debounce` (`sym_defer_g`, 5 ms; one timer for the whole keyboard) |
| `0x08005764` | `action_exec` |
| `0x08006D88` | `keymap_key_to_keycode` |
| `0x08007DD0` | `dynamic_keymap_get_keycode` |
| `0x08005554` → `0x080092F0` | `reset_keyboard` → `bootloader_jump` |
| `0x08009304` | Early boot: `0xDEADBEEF` → jump to ROM |
| `0x08009254`, `0x080091BE` | `timer_read32`, `timer_elapsed32` |
| `0x080099D0` | Wired USB send (`host_driver` at `0x200035FC` → `0x20000CE8`) |

**Fn + Left Shift + Esc on stock:** Fn + Left Shift → layer 4, whose Esc is `QK_BOOT` → `reset_keyboard()` → `bootloader_jump()` writes `0xDEADBEEF` to `0x20006FFC` and resets → early boot jumps to the ROM. This build keeps the same keymap route.

## Lofree's code

| Address | What |
|---|---|
| `0x0800697E` | Lofree task in the main loop: mode handling (`0x08002474`) and slider / 500 ms check (`0x08003B1C`) |
| `0x0800252C` | `set_mode`: switches QMK's host driver between USB and radio. Mode byte at `0x20000C78` (1 wired, 2 wireless) |
| `0x080022F4` | `set_transport(config, mode, reset)`: `A6` commands to the radio |
| `0x0800CF3C`, `0x0800CF22` | Radio packet build and checksum |
| `0x0800DCD8` | Radio TX queue (312-byte ring at `0x2000437C`); drops silently when full |
| `0x080094F8` | UART3 set to 115200 |
| `0x0800CF9C` | Radio `send_keyboard`; drops a report if an identity check is unanswered for 1 s and the module's version byte is above `0x36` |
| `0x0800D82E` | Identity reply check |
| `0x08003D50` | `A6 9E` / `A6 FF` after selecting a device |
| `0x0800EB58` | Chip check before every radio packet: hangs (`b .`) unless factory info at `0x1FFFF200` masked with `0xF0003FFF` is `0x30002980`. Not relevant to this build, which doesn't run stock's radio code |
| `0x200011D0` | Battery level from the radio (stored unchecked, starts at 100) |
| `0x20000C7C` | Backlight timeout: 60 s, wireless only |

## Touch bar

| Address | What |
|---|---|
| `0x08002F80` | UART1 frame parser (types `f`, `0x80`, `a`; ends `e` or `\n`) |
| `0x0800307E` | Parser call in the task |
| `0x08003040`, `0x0800306A` | Command resend every 50 ms until answered |
| `0x08004E40–0x08004F0A` | Position callback: the step logic this build transcribes |
| `0x08004EC0` | 49 ms contact gap |
| `0x08004D98` | Step function: picks volume or brightness, then `tap_code` |
| `0x08005254` | `80 00 65` (or `80 FF 65`) at start-up |
| `0x080042F8`, `0x080043B4` | Bar on / off commands |
| `0x08003990`, `0x08003994` | `80 0A 65` before sleep; waits up to 1 s |
| `0x200044D8` bit 3 | "Touch bar enabled" setting |

## Sleep

| Address | What |
|---|---|
| `0x08002904` | Power state machine with three sleep reasons |
| `0x08002A10`, `0x08002BC0` | The way into STOP: ChibiOS-Contrib's WB32 RTC demo `stop_mode_entry()`; `0x08002BC0` switches to the 8 MHz internal clock and stops the PLL |
| `0x08002A44` | Columns driven and rows armed only for reason 0 (idle) |
| `0x0800BE4C` | Arm one EXTI line: port, edges, clear, unmask (interrupt, not event) |
| `0x0800E04C`, `0x0800E018` | Regulator blobs before / after the sleep (`pre_lp_code`, `post_lp_code`) |
| `0x08002850` | `A6 11` to the radio before a low-battery sleep |
| `0x08004010` | Idle / battery state machine; `0x08004036` `movw #10000` (10 s), `0x0800403E` `cmp r9,#3` (battery ≤ 3 %) |
| `0x08003314` | Link timeouts: 10 s reconnecting, 60 s pairing, at once for rejected / not paired |
| `0x08003464` | Reason 1 for a link timeout only with USB transport and no cable |
| `0x0800347E` | In wireless mode: an immediate reason-0 sleep, keys armed |
| `0x08003B72` | Reason 1 for slider off without cable |
| `0x080039F2` | Reason 1 for a start in USB mode without cable |
| `0x08003C2E` | After a reason-1 wake by cable or slider: restart the chip |

## Main loop stalls (for reference)

`usb_endpoint_in_send()` (`0x08009E90`) waits up to 100 ms when the host stops reading an endpoint, then throws queued reports away; `suspend_power_down()` (`0x080091E8`) waits 17 ms per loop while USB is suspended; `restart_usb_driver()` (`0x08009944`) waits 50 ms on mode changes. Nothing else blocks in the wired path.

## Open questions

- A second route into `reset_keyboard()` near `0x08003B1C`, tied to the slider pins and a 500 ms timer: possibly a factory way into DFU. Not explored.
- The flash above 64 KiB reads as zeros: erased, or not there (the chip may be the 128 KiB part).
- The SPI flash chip's size and ID.
- Where the BOOT0 pad is, if there is one.
