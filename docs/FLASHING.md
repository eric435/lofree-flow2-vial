# Flashing

How to back up, write and restore the Flow 2's firmware, check the result, and recover when something goes wrong.

**Mac 100-key board, and you only want the tested image?** `python3 flow2.py` does the steps below in one go: [INSTALL.md](INSTALL.md).

## Words

| Word | Meaning |
|---|---|
| **DFU mode** | The chip's update mode, run by the bootloader in ROM. The keyboard doesn't type; the computer can read and write the flash |
| **Dump** | The flash, read from the keyboard into a file |
| **Stock** | The firmware Lofree put on the keyboard |
| **Image** | A file to write to the keyboard |
| **Readback** | The flash read again after a write, to check it |

## Why this is recoverable

The DFU bootloader is in **mask ROM**: no flash write can damage it. That does not make every state recoverable. Two things can leave a keyboard with no way back, and both come down to starting a firmware that **can't get into DFU mode**, because every way in runs through the firmware:

- an image for the wrong board, or a broken one, that boots but reads the wrong pins;
- a write that was interrupted, followed by a restart or a power cut, which starts a half-written image. **Pulling the cable is a power cut:** with the slider on wired the keyboard has no power without it (measured).
 So this build has several ways in that don't share code ([SAFETY.md](SAFETY.md)), `flow2.py` checks the board (your dump, the image, and the keyboard on the cable), reads back every write, and restarts the keyboard only if the readback matches. **While the keyboard sits in DFU mode you can always write again: so after any write that did not end in `readback matches`, leave it there.**

**Not available:** a hardware way in. Like similar chips the WB32 probably starts the ROM bootloader when a BOOT0 pin is high at power-on, but its pad hasn't been found on the Flow 2 board.

## Rules

1. **Never use `-t` / `--toolbox-mode`** with `wb32-dfu-updater_cli`. It "disables read protection", which on these chips can erase the whole flash. `flow2.py` refuses to pass it.
2. **Back up before the first write.** Keep a copy that is not on this computer.
3. **Slider on wired, cable straight into the computer** (no hub or KVM). With the slider on wireless the keyboard is not on USB, and DFU mode can't be seen.
4. **Never restart the keyboard, and never slide it to off, after a write that failed or was interrupted.** Write again, or restore, first.
5. **Images must fit in 64 KiB.** `restore` writes back the first 64 KiB, where all of stock's code is (more only if your dump has data above them); `flow2.py flash` refuses anything larger.
6. **Use the dump of the keyboard you are writing to.** Never another keyboard's, also not one of the same model.
7. **Don't flash with `make …:flash` or `qmk flash`** from the vial-qmk checkout. They work, and skip every check here.

## Enter DFU mode

Cable in, slider on **wired**, then either:

- **Fn + Left Shift + Esc** (stock and this build), or
- **Esc + Left Shift held 2 s** (this build only; it reads the raw key matrix).

The keyboard stops typing. Check:

```bash
wb32-dfu-updater_cli --list        # one "Found DFU" line
```

Leave DFU mode without writing: `wb32-dfu-updater_cli --reset`, or unplug the cable, wait 10 s and plug it in again (on wired that cuts the power).

On wireless without the cable both shortcuts switch the radio light on and wait for the cable: nothing else works until it goes in. Then slide to wired to see DFU mode. After about a minute and a half without the cable (1 min 34 s measured) the keyboard enters DFU mode anyway and all lights go out; plugging the cable in and sliding to wired then shows it (confirmed on the keyboard). On wired without the cable no shortcut does anything: the keyboard has no power there.

## 1. Back up

Once, before your first write, in DFU mode:

```bash
python3 flow2.py backup
```

It reads 256 KiB twice into `firmware/stock/flow2_full.bin` and `flow2_full_check.bin`, stops if they differ, never overwrites an existing backup, and then identifies the dump.

## 2. Identify

```bash
python3 flow2.py identify firmware/stock/flow2_full.bin
```

It answers two questions, separately.

**Which firmware is it?** Dumps are identified by the SHA-256 of their first 64 KiB (the flash above them isn't part of the firmware; on the tested keyboard it reads as zeros). This project's images and Lofree's update images are shorter than 64 KiB, so they are recognised by the hash of the image itself, also at the start of a dump.

**Which board is it?** Stock is QMK, so its image holds the matrix pins as one table (columns, then rows) and the USB product ID in its device descriptor. `flow2.py` looks for the table and ID of each variant ([VARIANTS.md](VARIANTS.md)); both must match. This works on a stock version the project has never seen, and on this project's own images.

| Result | Meaning |
|---|---|
| `KNOWN: STOCK` (`3075b0fa…e39e9`) and `BOARD: mac_100` | The stock firmware this port was made from. Go on |
| `KNOWN: VIAL` | The keyboard already runs this project's tested image. Not a stock backup |
| `This is a Vial firmware, not Lofree's stock` | A build of this project, or another Vial firmware (recognised by Vial's USB serial number). Every image `build.sh` makes says this, and so does a dump of a keyboard that runs one. **Not a stock backup:** `restore` would write it back, not stock |
| `BOARD: <variant>` (not `mac_84`), no `KNOWN` line, not Vial | A stock version the project hasn't seen, on a board it has a variant for. Don't flash until the firmware has been compared: [TESTING.md](TESTING.md). "What the board check covers" below says why |
| `BOARD: mac_84` and `MATCHES what the project predicted` | The Mac 84-key board, as [predicted](VARIANTS.md#the-mac-84-key-board-predicted). `flash` accepts it, but the build is **not tested on any keyboard**: you would be the first. Read [TESTING.md](TESTING.md) |
| `BOARD: mac_84` and `DOES NOT MATCH` | The keys may sit elsewhere than predicted. **Don't flash** (`flash` refuses); report it: [TESTING.md](TESTING.md) |
| `BOARD: win_…` | A Windows-layout board. Its variant is **built but not tested on any keyboard**: you would be the first. Follow [TESTING.md](TESTING.md), and don't flash before the go-ahead described there |
| `UNKNOWN board` | No variant matches. **Don't flash.** [VARIANTS.md](VARIANTS.md#adding-a-board) says how to add one |
| `WARNING the dump is empty` | Read protection may be on. Stop. **Don't use `-t`** |

`flow2.py flash` and `restore` run the same check three times: on the image, on your dump, and on the first 64 KiB they read from the keyboard on the cable right before the write. They refuse if any two disagree. If the keyboard's flash is not recognised at all they refuse too, unless you pass `--allow-unknown-device`: that is only for writing again to the same keyboard after a write that failed.

### What the board check covers

It covers the matrix (which pins the keys are on) and the USB ID. With the right matrix, every key and both DFU shortcuts read the right pins. For `mac_84`, which was predicted without a firmware image, `flash` also wants the factory keymap in your dump to be the predicted one.

It does **not** prove that the rest of the board is the same as on the tested keyboard: the slider (B9, C14), the cable line (C15), the radio and touch bar serial ports, the lights and the SPI flash are used from the code, not from a table that could be compared. On Lofree's three v14 images that code is the same as on the tested board's stock, instruction for instruction, apart from about 30 small edits ([VARIANTS.md](VARIANTS.md#how-much-the-stock-firmwares-share)), so the same hardware is very likely. A board whose stock is another version again is one step further from what was compared.

What a wrong guess costs depends on what is wrong:

- **Wrong keymap only:** Esc + Left Shift held 2 s and Esc held while plugging in read the matrix, not the keymap, and still work.
- **Wrong matrix** (the board check exists to prevent this): no key is read where it is, so neither shortcut works, and neither does Esc at start. A firmware that runs normally never trips the hang timer or a fault. **Nothing is left** short of a debug probe on the chip's SWD pins.
- **Cable line not on C15, or never reading high:** Esc at start, the hang timer and the fault handlers never reach DFU mode once the main loop runs. The two shortcuts still should, after the time limit on the cable wait: press one on wireless, wait until the lights go out (1 min 34 s), then cable in and slider on wired. The limit is confirmed on the tested keyboard, but not on a board where C15 really is wrong ([SAFETY.md](SAFETY.md#what-every-route-depends-on)).

Your dump can always be written back with `restore` whatever its hash, but only from DFU mode. That is why stage 0 and the checks straight after flashing come before anything else, and why being first on a board is a real risk.

## 3. Prove the write path (stage 0)

Write your own stock code back, unchanged. This proves that writing and reading back work on your computer before anything new goes on.

```bash
python3 flow2.py restore --stock firmware/stock/flow2_full.bin
```

## 4. Flash

Build first ([BUILDING.md](BUILDING.md)) and check the hash. Only the `mac_100` images with the hashes in [STATUS.md](STATUS.md#status) have been on a keyboard; for any other hash `flow2.py` says `not a known image (untested)`. Then, in DFU mode:

```bash
python3 flow2.py flash firmware/builds/flow2_mac_100_touch3_vial.bin --stock firmware/stock/flow2_full.bin
```

`flow2.py`:

1. refuses an image above 64 KiB, or not a whole number of 256-byte pages;
2. checks the stack pointer and reset vector (this image's happen to equal stock's, `0x20000400` / `0x080001B9`, so no `--allow-vector-change` is needed);
3. shows the image's SHA-256, whether it is a known image, and the changed ranges against your dump (for a whole new firmware, nearly everything; it lists the first 20);
4. checks for exactly one DFU device, reads its first 64 KiB, and refuses unless it is the board the image and your dump are for;
5. asks you to type `flash`;
6. writes, reads back, and restarts the keyboard **only** if the readback matches. If the write or the readback fails it says so and leaves the keyboard in DFU mode.

**Save your Vial layout first** if you have one: every build with changed source resets it.

## After flashing

Stop at the first check that fails and go to [recovery](#when-something-goes-wrong).

**Every time** (cable in, slider on wired):

1. Every key types.
2. Fn + Left Shift + Esc enters DFU mode (`--list` finds it); `--reset`.
3. Esc + Left Shift held 2 s enters DFU mode; `--reset`.

**First time with this image, then as needed:**

4. Vial finds the keyboard; it shows a knob right of the keys. Unlock with Esc + Enter.
5. Wireless: unplug, slider on wireless, Fn + 1 (hold 3 s to pair a new computer). Typing works. The same for 2.4 GHz with Fn + 4.
6. Touch bar: slide changes the volume, Fn + slide the brightness. Set a key on the knob's middle key in Vial: a tap types it once. Details: [TOUCHBAR.md](TOUCHBAR.md#owner-test).
7. Idle sleep: on wireless, leave it 60 s (lights go out), press Space, wait 2 s, type: it arrives. [SLEEP.md](SLEEP.md#owner-tests) has the full sleep tests.
8. Status page: [tools/radio_status.html](../tools/radio_status.html) in Chrome, Vial closed, cable in, slider on wired. *Black box, Last run* should not say *hang* or *crash*.

## Go back to stock

DFU mode, then:

```bash
python3 flow2.py restore --stock firmware/stock/flow2_full.bin
```

It writes stock's code back: the first 64 KiB, which cover all of this image (more, in whole 64 KiB steps, if your dump has data above them; the tested keyboard's has none). Stock's settings are in another block of the SPI flash and should still be there; your stock VIA layout is worth saving anyway.

## When something goes wrong

| What you see | Do this |
|---|---|
| `no keyboard in DFU mode` | Slider on wired, cable straight in, then the shortcut again |
| `the two dumps differ` | Another cable or port, then `backup` again. Write nothing |
| `the readback does NOT match`, or `reading the flash failed` after `writing ...` | Don't unplug, don't slide to off: it is still in DFU mode. Run the same command again; if it fails again, `restore`. If it then says the keyboard is not recognised, add `--allow-unknown-device` |
| The write never finished (computer slept or crashed) | The same: leave the cable in and the slider alone, and run the same command again. **Don't** use the power-cut row below: it would start a half-written image |
| The cable came out during a write | On wired that cut the power, and plugging in starts whatever part of the image was written. Slider on wired, hold Esc, plug the cable in, keep Esc down 2 s, then `--list`. If that fails, try both shortcuts. A half-written image may also fault early and enter DFU mode by itself. There is no guaranteed way back from here: keep the cable firmly in during a write |
| `the keyboard that is plugged in is a …` | The dump or the image is for another board than the one on the cable. Nothing was written. Use this keyboard's own dump |
| On wireless, keys do nothing | Plug the cable in and slide to wired (it may be waiting for the cable after a DFU shortcut, in DFU mode after waiting for it, or in low-battery sleep). `wb32-dfu-updater_cli --list` says whether it is in DFU mode; `--reset` leaves it |
| Nothing works, cable in or not (and no write was interrupted) | Cut the power: slider on **wired**, unplug, wait 10 s (or slider **off** with the cable out). Cable in, slider on wired |
| It boots and types, but something is wrong | Either DFU shortcut, then `restore`, or flash the last image that worked |
| Typing doesn't work, so no shortcut through the keymap | Esc + Left Shift held 2 s (raw matrix, no keymap) |
| No shortcut reaches DFU | Slider on wired, cable out, 10 s. Hold Esc, plug the cable in, keep Esc down 2 s (route 3, confirmed on the keyboard; it also erases the Vial settings). If the main loop hangs for 10 s with the cable in, the firmware jumps to DFU by itself (emulator-tested only) |
| The keyboard vanished from the computer in the middle of a long Vial macro | The hang timer took a macro of more than 10 s for a hang and went to DFU mode. `wb32-dfu-updater_cli --reset`; keep macros shorter |
| Vial layout gone | Expected after a new build: load the layout you saved |

## Manual commands

`flow2.py` runs these for you; use them only if you know why.

```bash
wb32-dfu-updater_cli --list
wb32-dfu-updater_cli --upload dump.bin --upload-size 262144
wb32-dfu-updater_cli --dfuse-address 0x08000000 --download image.bin
wb32-dfu-updater_cli --upload readback.bin --upload-size 64000     # the image's size in bytes
shasum -a 256 readback.bin image.bin
wb32-dfu-updater_cli --reset
```

- Use 262144 (256 KiB) for a full dump: `256000` silently cuts off the end.
- The tool does not check what it wrote. Compare the readback before `--reset`.
