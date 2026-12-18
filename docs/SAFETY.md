# Safety model

A flash write can't damage the DFU bootloader: it is in mask ROM. The keyboard **can** still be left running a firmware that never reaches DFU mode again (a wrong or broken image, or a half-written one that was restarted), and since no hardware way into the bootloader is known on this board, that would be the end short of a debug probe. On wireless it runs from its battery, so nothing restarts it there; on wired, unplugging the cable cuts its power (measured), which restarts the firmware but doesn't get you into the bootloader. Everything here is about keeping a way back.

## Ways into DFU mode

| # | Route | Path through the code | Status |
|---|---|---|---|
| 1 | **Fn + Left Shift + Esc** | `QK_BOOT` on layer 4 → `process_record_quantum` → `reset_keyboard` → `shutdown_quantum` → `shutdown_kb` → `radio_release_now` (radio keys released) → `bootloader_jump` → `dfu_now` | Confirmed on the keyboard |
| 2 | **Esc + Left Shift held 2 s** | `matrix_scan_kb` reads `raw_matrix` (before debounce and keymap) → `radio_release_now` → `bootloader_jump` | Confirmed on the keyboard |
| 3 | **Esc held while starting** | QMK bootmagic → `bootmagic_should_reset` (only with the cable in; after a sleep wake only if the cable woke it) | Confirmed on the keyboard |
| 4 | **Main loop stopped for 10 s** | ChibiOS virtual timer every 500 ms → `hang_check` → `rescue` | Emulator only |
| 5 | **CPU fault** | `HardFault_Handler` (also MemManage, BusFault, UsageFault) → `rescue` | Emulator only |

- `bootloader_jump` (this build's override): without the cable, switch the radio light on and wait until C15 has read high 100,000 times in a row, or until the loop has run 400,000,000 times (`FLOW2_CABLE_WAIT_LOOPS`: a counted loop, since interrupts are off; 1 min 34 s measured on the keyboard); then `dfu_now`: write `0xDEADBEEF` to the last word of RAM and reset. QMK's `enter_bootloader_mode_if_requested()` sees it early in the next start and jumps to the ROM.
- `rescue` notes the cause in the black box. Before the main loop's first pass it goes straight to `dfu_now`. After it: with the cable in, `bootloader_jump`; without, a plain restart (DFU mode couldn't be seen anyway).
- **DFU mode is only visible with the cable in and the slider on wired.**

"Confirmed" means: on the Mac 100-key board, with the image `ea482343…` that `./build.sh mac_100` gives from the source at tag `v0.1.0` (2026-12-16). In v0.2.0, the image tested since, the code of all these routes is identical or address-only. Routes 1 and 2 with the cable in, route 3 from a power cut (slider on wired, cable out, Esc held while plugging in), and routes 1 and 2 on wireless without the cable up to and including the time limit.

### What every route depends on

- **The cable line, C15.** `bootloader_jump` waits for it, `bootmagic_should_reset` refuses without it, and `rescue` restarts instead of entering DFU without it. On a board where C15 is not the cable line, or never reads high, routes 3 to 5 never reach DFU once the main loop runs. Routes 1 and 2 still do, after the wait's time limit: on wireless, press the shortcut, wait until the lights go out (1 min 34 s), then cable in and slider on wired. Confirmed on the Mac 100-key board, where C15 works: the limit fires, and the ROM bootloader entered without the cable shows up on USB when the cable goes in afterwards. Not tried on a board where C15 really is wrong. It is measured on the Mac 100-key board and assumed, from the firmware comparison, for the others.
- **The matrix.** Routes 1 to 3 read Esc at (0,0), and 1 and 2 Left Shift. An image for another board's matrix has none of them.
- **Routes 4 and 5 can't be triggered by hand.** They help when the firmware hangs or faults, not when it runs well but wrongly.
- **A Vial macro longer than 10 s looks like a hang** (QMK doesn't scan the matrix while it plays one), so route 4 fires in the middle of it.

**Firmware-independent recovery:** without the cable the chip has power only with the slider on wireless. Slider on wired (or off), cable out, 10 s, cable in on wired restarts any firmware from scratch, after which routes 1 to 3 are available again. This restarts the firmware that is in the flash; it is no help, and does harm, after an interrupted write ([FLASHING.md](FLASHING.md#when-something-goes-wrong)).

**Not covered:** a hang before the hang timer starts, or with interrupts off for good, *and* a firmware that hangs again right after every power-up. The chip's hardware watchdog would cover more but isn't used: it couldn't be confirmed that it stops in the ROM bootloader, and a reset in the middle of a flash write would be worse.

## The gate: static comparison, not emulation

A new image is proposed for flashing only when:

1. It builds reproducibly and its SHA-256 is written down.
2. It is **≤ 65,536 bytes** (`flow2.py` refuses more; the comparison checks it too).
3. **`tools/compare_images.py LAST_TESTED.elf NEW.elf`** shows every function on the DFU-critical list as *identical* or *address-only*, or each *DIFFERS* is read line by line and explained as intended and harmless to the routes above. The baseline is the `.elf` of the **last image proven on the keyboard**, not the last one built.
4. `deep_sleep` has exactly one caller (`housekeeping_task_kb`), and the only `wfi` instructions are in `sleep_stop` and ChibiOS's idle thread. The comparison checks both and exits 1 if either fails, or if anything in 3 is left to read.
5. Optional but cheap: `tools/emulate_vial.py` says `ALL PASS` (15 s; boots, keys, every DFU route).

The DFU-critical list (`DFU_CRITICAL` in the script): `bootloader_jump`, `rescue`, `bootmagic_should_reset`, `bootmagic_scan`, `bootmagic`, `hang_check`, `HardFault_Handler`, `blackbox_note`, `blackbox_init`, `matrix_scan_kb`, `process_record_kb`, `process_record_quantum`, `process_record_quantum_helper`, `reset_keyboard`, `mcu_reset`, `enter_bootloader_mode_if_requested`, `shutdown_kb`, `keyboard_pre_init_kb`, `keyboard_post_init_kb`, `deep_sleep`, `sleep_stop`, `housekeeping_task_kb`, `shutdown_quantum`, `radio_release_now`.

**The baseline.** The image proven on the keyboard is the `mac_100` build of tag `v0.2.0` (`caed9fa4…`); building it again with the same toolchain gives the same `.elf`. It was compared with v0.1.0 (`ea482343…`): two DIFFERS, both for the "Sleep now" key ([VARIANTS.md](VARIANTS.md#the-sleep-now-key-compared-with-v010)). v0.1.0 was itself compared with the image the keyboard ran before it (`32cd9788…`): one DIFFERS, `bootloader_jump`, read and then tested ([VARIANTS.md](VARIANTS.md#the-v010-builds-compared-with-the-builds-before)). The Windows-layout images have no hardware-proven baseline of their own board.

**Why static:** the emulators can't model what actually failed on this chip. Three sleep builds passed a long sleep emulator and failed on the keyboard; the emulator steps over `wfi` and has no STOP mode. A comparison against a hardware-proven image answers the question that matters (did any DFU path change?) in a second, and a *DIFFERS* points at exactly the lines to review.

## Staged flashing

Each flash proves one thing, with the smallest change that proves it, and the previous image ready to go back to:

- **Stage 0:** `restore` your own stock: proves write and readback.
- **Then one new capability per image.** This port grew as: radio (with wired) → lights → idle sleep with restart on wake (after three failed resume-in-place attempts) → touch listen-only plus low battery → touch in use. The touch bar ran in listen-only mode first (counting, sending nothing) before any event reached the keymap.
- **After every flash:** every key, both DFU shortcuts, then the new feature. Read the black box on the status page before switching off.
- **The owner approves each write** after seeing the image, its hash, the changed ranges and what the stage proves.

## Adding a feature safely

1. **Never block the main loop.** No waiting on a peripheral without a timeout; writes to a UART never wait (see `write()` in `radio.c` and `touch.c`: the touch driver queues a whole command or none of it; the radio driver may cut a packet when the queue is full and relies on the ACK and its resend). The hang timer fires at 10 s, but a stall far shorter than that already loses keys.
2. **Interrupts below the hang timer.** The hang timer's tick is priority 8; anything new goes at a higher number (UARTs are 12, the backlight 14) so it can't starve route 4.
3. **Leave the DFU paths' inputs alone:** the matrix pins and `raw_matrix`, C15 (cable), B7 (radio light), the last word of RAM, and the fault vectors.
4. **In `process_record_kb`, return `false` only for your own keycodes** (the build also swallows QMK's output-selection keycodes, and digits and Enter while a time is being typed), and never for `QK_BOOT`. Swallowing anything else can swallow `QK_BOOT`.
5. **Raw HID:** use VIA "get keyboard value" (`02`) with an id Vial doesn't use (this build uses `F2`–`F5`).
6. **Anything that stops clocks or sleeps** keeps the restart-on-wake design and goes through the one `deep_sleep()` call site. Note progress in the black box (`blackbox_at()`), so that a failure on the keyboard tells you where it stopped.
7. **Mind the size:** 2,816 bytes were left in the tested image; the current builds have 1,536 to 2,048 ([VARIANTS.md](VARIANTS.md#builds)).
8. **Build a listen-only or no-op stage first** where the feature can be observed (counters on the status page) without changing behaviour.
9. **Keep the `.elf` of every image you flash** as the next baseline, and run the gate above.
10. **Settings:** any change to the shared files or to a variant's own folder under `vial/keyboards` changes that variant's `BUILD_ID`, which resets the saved Vial keymap ([BUILDING.md](BUILDING.md#reproducible-builds-and-build_id)). Say so before each flash.
