# Install without building

For the **100-key, Mac-layout** Flow 2 that still runs Lofree's firmware. You install one tool and run one command. Any other Flow 2: [TESTING.md](TESTING.md).

**Which layout is it?** The Mac layout has four keys left of the space bar, and the first is Fn. The installer also checks the board itself and refuses any other.

> Not affiliated with Lofree, at your own risk. This has run on **one** keyboard. The Flow 2 has no reset button: if a write is cut off and the keyboard then restarts, there may be no way back without opening it.

## What you need

- a Mac (nothing else has been tried), and a second keyboard, such as the MacBook's own: the Flow 2 can't type during the install
- a USB cable straight into the computer, without a hub
- [Homebrew](https://brew.sh), and through it the tool that talks to the keyboard's update mode ([its source](https://github.com/WestberryTech/wb32-dfu-updater)):

```bash
brew install wb32-dfu-updater_cli
```

`git`, `curl` and Python 3 are already there: they come with macOS and the Apple command line tools that Homebrew installs. Nothing else is installed: no compiler and no Python packages.

## Install

1. If you changed your keys in VIA, save that layout to a file. It can't be carried over, but you will want it if you go back.
2. Get this repository:

   ```bash
   git clone https://github.com/eric435/lofree-flow2-vial
   ```

   ```bash
   cd lofree-flow2-vial
   ```

3. Keep the computer from going to sleep, and start the installer:

   ```bash
   python3 flow2.py install
   ```

4. When it asks, put the slider on **wired**, plug in the cable and press **Fn + Left Shift + Esc**. It finds the keyboard by itself.
5. It saves a backup of Lofree's firmware in `firmware/stock/`. **Copy that file somewhere that isn't this computer.**
6. Type `flash` twice: once to write your own firmware back unchanged, which proves that writing works, and once for the Vial image.

**If a write fails or is interrupted:** leave the cable in, don't touch the slider, and don't restart the keyboard. Run the same command again, with `--allow-unknown-device` if it asks for that.

## Check

Do these straight away, in this order, with the cable in and the slider on wired. If one of the first three fails, [go back](#go-back-to-lofrees-firmware).

1. Every key types.
2. **Fn + Left Shift + Esc** enters update mode. The first command shows a `Found DFU` line, the second leaves update mode:

   ```bash
   wb32-dfu-updater_cli --list
   ```

   ```bash
   wb32-dfu-updater_cli --reset
   ```

3. **Esc + Left Shift held for 2 seconds** enters it too. Check and leave the same way.
4. [Vial](https://get.vial.today) finds the keyboard. Unlock with Esc + Enter.
5. Bluetooth: unplug, slider on wireless, hold Fn + 1 for 3 seconds to pair.

More checks: [TESTING.md](TESTING.md#the-checks).

## Go back to Lofree's firmware

Cable in, slider on wired, Fn + Left Shift + Esc, then:

```bash
python3 flow2.py restore --stock firmware/stock/flow2_full.bin
```

If the installer named another backup file, use that one. If the shortcut doesn't work: [FLASHING.md](FLASHING.md#when-something-goes-wrong).

## What the installer does

It is the `cmd_install` function in [flow2.py](../flow2.py), a plain script you can read first. It uses the network once, for the download.

| Step | What happens | It stops if |
|---|---|---|
| 1. Image | Downloads `flow2_mac_100_touch3_vial.bin` from [release v0.2.0](https://github.com/eric435/lofree-flow2-vial/releases/tag/v0.2.0) with `curl`, into `firmware/release/` | its SHA-256 isn't `caed9fa4d0c0defe274d0991e8d66e273b63ab39408b43d2e5d0750ff16bd78c` |
| 2. Keyboard | Reads the whole flash twice and saves it in `firmware/stock/`. It never overwrites a file there | the two reads differ, it is another board, or its firmware isn't the version this project was made from |
| 3. Trial write | Writes your own firmware back and reads it again | you don't type `flash`, or what it reads back differs |
| 4. Vial | Writes the image, reads it back, and restarts the keyboard | the same: the keyboard is then **not** restarted, and stays in update mode |

A keyboard that already runs a Vial build of this project skips step 3, and is only written to if a backup of Lofree's firmware is in `firmware/stock/`. **That write resets the layout saved in Vial**, so save it to a file first.

The image is this repository's source at tag `v0.2.0`, and building it yourself gives the same bytes ([BUILDING.md](BUILDING.md)). The source on `main` can be newer than the image: the installer offers only what has been tested on a keyboard.
