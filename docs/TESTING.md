# Testing on your Flow 2

Testers are welcome for **every Flow 2, Mac or Windows layout**. This firmware has run on one keyboard so far.

| Your board | Where it stands | How you can help |
|---|---|---|
| 100 keys, Mac layout | Tested on one keyboard, [released](https://github.com/eric435/lofree-flow2-vial/releases) | Show that it works on a second one, and try what is [not yet confirmed](#c-not-yet-confirmed-on-any-keyboard) |
| 100, 84 or 68 keys, Windows layout | Built, never run on a keyboard | Stage 1 first. Stage 2 makes you the first |
| 84 keys, Mac layout | A [predicted](VARIANTS.md#the-mac-84-key-board-predicted) build, never run on a keyboard | Stage 1 first: your backup shows whether the prediction is right. If it is, you can go on to stage 2, as the first |

**Which layout is it?** The Mac layout has four keys left of the space bar, and the first is Fn. The Windows layout has three, with Fn right of the space bar.

There are two stages. **Stage 1 only reads your keyboard.** Stage 2 writes to it, and most boards need a maintainer's go-ahead first.

## Before you volunteer

**Stage 2 can leave your keyboard unusable.** There is no reset button. If this firmware is wrong about your board, it may have no way back to its update mode, and repair could then mean opening it and using a debug probe. The risk is highest on the Windows-layout boards and the Mac 84-key board, where nobody has tried it. Don't flash your only keyboard.

You need:

- a Lofree Flow 2, still running Lofree's firmware
- a Mac (nothing else has been tried)
- a USB cable that goes straight into the computer, without a hub
- to be comfortable running commands in Terminal

## Stage 1: check (nothing is written)

1. If you changed your keys in VIA, save that layout to a file.
2. Install the tool, and get this repository:

   ```bash
   brew install wb32-dfu-updater_cli
   ```

   ```bash
   git clone https://github.com/eric435/lofree-flow2-vial
   ```

   ```bash
   cd lofree-flow2-vial
   ```

3. Put the keyboard's slider on **wired** and plug in the cable.
4. Press **Fn + Left Shift + Esc**. The keyboard stops typing: it is in update mode (DFU mode). You need another keyboard, or copy and paste, for the next commands.
5. Read the firmware:

   ```bash
   python3 flow2.py backup
   ```

6. Copy `firmware/stock/flow2_full.bin` somewhere that isn't this computer. It is your way back to Lofree's firmware.
7. Restart the keyboard, and check that it types as before:

   ```bash
   wb32-dfu-updater_cli --reset
   ```

8. Open a [**Board check** issue](https://github.com/eric435/lofree-flow2-vial/issues/new?template=1-board-check.yml) and paste what step 5 printed. Leave out the line that starts with `file`: it contains your computer's user name.

If a step fails, stop there and say so in the issue. Nothing has been written, so restarting the keyboard is safe.

**Don't attach the backup to the issue.** It is Lofree's firmware, and issues are public.

### What happens next

| `flow2.py` printed | Next |
|---|---|
| `KNOWN: STOCK  Flow 2 full-size (100 keys) …` and `BOARD: mac_100` | The same firmware as on the tested keyboard. You can go on to stage 2 with the released image, without waiting |
| `KNOWN: STOCK  Lofree's v14 image …` and a `BOARD: win_…` line | Your firmware is the one the build was made from. Wait: a maintainer decides on stage 2 |
| `BOARD: mac_84` and `MATCHES what the project predicted` | Your board is what the build expects. You can go on to stage 2 without waiting, **at your own risk**: you would be the first. Please open the issue all the same |
| `BOARD: mac_84` and `DOES NOT MATCH` | The prediction is wrong for your keyboard. No flashing: `flow2.py` refuses it. Your issue helps to fix it |
| Any other `BOARD:` line, without a `KNOWN` line | Another firmware version. A maintainer will ask you to send the backup **privately**, to compare how it uses the hardware. No flashing until that is done |
| `UNKNOWN board` | There is no build for your board. No flashing |

**If you are asked for the backup**, the maintainer gives you an email address in your issue. Don't send it before that.

1. Zip `firmware/stock/flow2_full.bin`. Some mail filters block `.bin` files.
2. Put your issue's number in the subject, for example `Flow 2 backup, issue 12`.
3. Leave the `sha256 (all)` line in your issue as it is. The maintainer uses it to check that the file arrived intact.

A backup you send is used only for that comparison. It isn't published or passed on, and it is deleted when it is no longer needed.

**Unless yours is the first row or the `MATCHES` one, stop here until a maintainer says go in your issue**, even if `flow2.py` recognises your board.

**The exception, at your own risk:** experimental `.hex` files for the three Windows-layout boards are [published for QMK Toolbox](https://github.com/eric435/lofree-flow2-vial/releases/tag/v0.2.0-toolbox). (The Mac 84-key file there is different: run stage 1 first, and go on only if it says `MATCHES`.) You don't need a go-ahead for the Windows-layout ones, but nobody has run them on a keyboard. Follow the steps on that page in order: Lofree's own file for your exact model goes on first, and every key must work before you flash ours.

## Stage 2: flash

**First row above (`mac_100` with known stock)?** [INSTALL.md](INSTALL.md) does this stage with one command. Then do the checks below.

Use only the image meant for your board:

- **`KNOWN: STOCK  Flow 2 full-size` and `BOARD: mac_100`:** `flow2_mac_100_touch3_vial.bin` from [release v0.2.0](https://github.com/eric435/lofree-flow2-vial/releases/tag/v0.2.0). Its SHA-256 is `caed9fa4d0c0defe274d0991e8d66e273b63ab39408b43d2e5d0750ff16bd78c`.
- **`BOARD: mac_84` and `MATCHES`:** [`flow2_mac_84_touch3_vial.bin`](https://github.com/eric435/lofree-flow2-vial/releases/download/v0.2.0-toolbox/flow2_mac_84_touch3_vial.bin). Its SHA-256 is `b6f1db9dbb01f59d43f06c20985a32da93789beff8a8282fd4512f75697125d5`. Flash it with `flow2.py` only, never with QMK Toolbox.
- **Every other board:** only after the go-ahead in your issue, which names the image and its SHA-256.

Do this when you have time to finish, and keep the computer from going to sleep.

**If a write fails or is interrupted: leave the cable in, don't touch the slider, and don't restart the keyboard.** Pulling the cable starts a half-written firmware. Run the same command again. Add `--allow-unknown-device` only if it then says that the keyboard isn't recognised. If it fails again, say so in your issue and leave the keyboard as it is.

1. Download the image into the `lofree-flow2-vial` folder and check that its hash is the one given for your board:

   ```bash
   shasum -a 256 flow2_*_vial.bin
   ```

2. Enter update mode (Fn + Left Shift + Esc) and write your **own** firmware back. This proves that writing works on your computer:

   ```bash
   python3 flow2.py restore --stock firmware/stock/flow2_full.bin
   ```

   It asks you to type `flash`. It must end with `readback matches`. Check that the keyboard types.

3. Enter update mode again and flash the image. Use your image's file name; this is the Mac 100-key one:

   ```bash
   python3 flow2.py flash flow2_mac_100_touch3_vial.bin --stock firmware/stock/flow2_full.bin
   ```

   Before you type `flash`, check that the `sha256` it shows is the one given for your board and that `board` names your model. On any board but the Mac 100-key one, `not a known image (untested)` is expected.

4. Do the checks below, then open a [**Test results** issue](https://github.com/eric435/lofree-flow2-vial/issues/new?template=2-test-results.yml).

Never use `qmk flash`, `make …:flash`, or `wb32-dfu-updater_cli` with `-t`.

## The checks

Do them in this order, with the cable in and the slider on **wired**.

### A. Keys and the way back

**Stop at the first failure in this part** and [go back to Lofree's firmware](#going-back).

1. Every key works. On a Windows-layout board press Fn + M first, for its Mac layer. An online keyboard tester shows the keys that don't type a character.
2. Windows-layout boards only: press Fn + N (Windows layer). Every key works.
3. Fn + Left Shift + Esc enters update mode. This command shows one `Found DFU` line:

   ```bash
   wb32-dfu-updater_cli --list
   ```

   Leave update mode with `wb32-dfu-updater_cli --reset`.
4. Hold Esc + Left Shift for 2 seconds. It enters update mode too. Check with `--list`, then `--reset`.

### B. Everything else

A failure here doesn't put the keyboard at risk. Note it and go on.

5. [Vial](https://get.vial.today) finds the keyboard, and its picture matches your keys. Unlock with Esc + Enter. Change one key, try it, and change it back.
6. Backlight: the brightness keys and Fn + Left / Right (mode) work. Caps Lock lights its light.
7. Touch bar: sliding changes the volume, and Fn + slide the brightness.
8. Bluetooth: unplug the cable and put the slider on wireless. Hold the Bluetooth 1 key for 3 seconds to pair, then type. This replaces what was paired in that slot.
9. 2.4 GHz: with Lofree's dongle plugged in, press the 2.4 GHz key and type.
10. Sleep: on wireless, leave the keyboard alone for 90 seconds. The lights go out after about 60. Press Space, wait 2 seconds, and type. The Space itself is usually lost.

| Keys | Mac layout | Windows layout, 100 and 84 keys | Windows layout, 68 keys |
|---|---|---|---|
| Bluetooth 1, 2, 3 | Fn + 1, 2, 3 | Fn + 1, 2, 3 | Fn + Q, W, E |
| 2.4 GHz | Fn + 4 | Fn + 4 | Fn + R |
| Backlight brightness | F5, F6 | F5, F6 (Windows layer: Fn + F5, F6) | Fn + 5, 6 |

### C. Not yet confirmed on any keyboard

Optional, and most useful from Mac-layout testers, whose board is known to do parts A and B. Say in the results which ones you tried.

11. Shortcuts: Fn + Space turns the touch bar off and on. Fn + Tab swaps the F keys and the media keys (not on the 68-key board). On the Mac layout, F4 sends Cmd + Space, Fn + Delete locks the screen, and Fn + H sends F11. On the Mac 84-key board, say what the screenshot key left of Delete did under Lofree's firmware, alone and with Fn: ours is a guess.
12. Vial features, one at a time: a macro, a combo and a key override. Keep a macro shorter than 10 seconds: a longer one restarts the keyboard or puts it into update mode.
13. Battery: how long it lasts on wireless, and roughly how much you typed.
14. Pairing that nobody answers: turn off Bluetooth on the computers nearby, and on wireless hold a Bluetooth key for 3 seconds. The lights go out after about 60 seconds, and a key wakes it. This clears that slot's pairing.

### Already known

- Fn + Insert on the 84-key board and Fn + Tab on the 68-key board do nothing.
- Key sizes in Vial's picture may be slightly off. A key in the wrong place is worth reporting.
- On wireless without the cable, an update-mode shortcut freezes the keyboard for about a minute and a half and then turns all lights off. Plug in the cable, put the slider on wired, and run `wb32-dfu-updater_cli --reset`.

## Going back

Cable in, slider on wired. Enter update mode with either shortcut, then:

```bash
python3 flow2.py restore --stock firmware/stock/flow2_full.bin
```

If neither shortcut works and **no write was interrupted**: slider on wired, unplug the cable, wait 10 seconds, hold Esc, plug the cable in, and keep holding Esc for 2 seconds. Then look with `wb32-dfu-updater_cli --list`. More cases are in [FLASHING.md](FLASHING.md#when-something-goes-wrong).

## For the maintainer: before saying go

This is for every board except a `mac_100` with known stock firmware, whose testers use the release, and a `mac_84` that `flow2.py` says `MATCHES`, whose owner may go on alone. Still ask that owner for the backup: it would be the first image of that board.

1. **The stage 1 output** has a `KNOWN: STOCK  Lofree's v14 image` line and the matching `BOARD:` line, and the keyboard types again after the restart.
2. **Any other stock version:** first see whether another tester's issue has the same `sha256 64 KiB`; one backup is enough for both. Otherwise give the tester the project's email address in the issue. Save the file in `firmware/testers/issue-<number>/` (git-ignored), check that its SHA-256 is the `sha256 (all)` in the issue, and compare it with the v14 image (for `mac_100`, with the known stock dump). Only read it, never flash it to your own keyboard. Post the findings, not the file, and delete the file and the email afterwards. The board check covers only the matrix and the USB ID. Look at the cable line (C15), the slider (B9, C14), the radio and touch bar ports, the lights, the SPI flash and the sleep sequence ([STOCK-NOTES.md](STOCK-NOTES.md)).
3. **One tester per Windows-layout model at first.** Start with the 100-key board: its matrix is the tested board's. On the other two, three of the functions on the DFU-critical list differ ([VARIANTS.md](VARIANTS.md#compared-with-the-build-before-the-split)).
4. **Send the image yourself**, as a pre-release for that model only, with its SHA-256. Another compiler gives other bytes.
5. **Name the image and the hash in the go-ahead**, and be reachable while they flash.
6. **Afterwards**, update the status table in [STATUS.md](STATUS.md) and [VARIANTS.md](VARIANTS.md) with what was confirmed. Add the hash to `KNOWN_IMAGES` in `flow2.py` only then. Update the status table in the fork's readme too ([BUILDING.md](BUILDING.md#the-copy-in-the-vial-qmk-fork)).

`tools/emulate_vial.py` passes on all five variants (2026-12-18; `mac_84` against a [stand-in](VARIANTS.md#the-mac-84-key-board-predicted), not a real dump). That covers the keys and the routes into DFU mode, not the radio, the touch bar or sleep.
