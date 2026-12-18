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
2. Open Terminal and get the installer:

   ```bash
   git clone https://github.com/eric435/lofree-flow2-vial
   ```

   ```bash
   cd lofree-flow2-vial
   ```

3. Start it, and follow what it says:

   ```bash
   python3 flow2.py
   ```

It finds your keyboard, backs up Lofree's firmware, and then asks what you want:

| Type | What happens |
|---|---|
| **1** Do a test run first (recommended) | Writes Lofree's own firmware back. Your keyboard stays the same: this only checks that updating works |
| **2** Install Vial | Replaces Lofree's firmware with Vial |
| **q** Quit | Leaves your keyboard as it is |

**Copy the backup** (`firmware/stock/flow2_full.bin`) somewhere that isn't this computer.

**If something goes wrong during a write:** don't unplug the keyboard and don't move its switch. Choose 1 or 2 again. If the window closed, start the installer again from the same folder.

## Two quick safety checks

First, check that every key types. Then check that both ways into update mode work, because they are your way back. Keep the cable in and the switch on wired.

1. Press **Fn + Left Shift + Esc**. The keyboard stops typing. Start `python3 flow2.py`: it should say *Keyboard found*. Type **q** to restart the keyboard.
2. Hold **Esc + Left Shift for 2 seconds**, and do the same.

If a key or a check fails, go back to Lofree's firmware (below).

Then try [Vial](https://get.vial.today) (unlock with Esc + Enter), and Bluetooth: unplug, switch to wireless, hold Fn + 1 for 3 seconds to pair. More checks: [TESTING.md](TESTING.md#the-checks).

## Go back to Lofree's firmware

Start the installer again from the same folder, connect the keyboard as it says, and type **1**:

```bash
python3 flow2.py
```

If Fn + Left Shift + Esc doesn't work: [FLASHING.md](FLASHING.md#when-something-goes-wrong).

## What the installer does

It is the `install` function in [flow2.py](../flow2.py), a plain script you can read first. It uses the network once, for the download.

| Step | What happens | It stops if |
|---|---|---|
| Download | Gets `flow2_mac_100_touch3_vial.bin` from [release v0.2.0](https://github.com/eric435/lofree-flow2-vial/releases/tag/v0.2.0) with `curl`, into `firmware/release/` | its SHA-256 isn't `caed9fa4d0c0defe274d0991e8d66e273b63ab39408b43d2e5d0750ff16bd78c` |
| Check and back up | Reads the whole flash twice and saves it in `firmware/stock/`. It never overwrites a file there | the two reads differ, it is another board, or its firmware isn't the version this project was made from |
| Write (your choice) | Checks the board again, writes, and reads everything back. After a test run the keyboard stays in update mode; otherwise it restarts | what it reads back differs: the keyboard is then **not** restarted, and you can try again |

**Every run writes a log** with the hashes, the changed ranges and the tool's output: `firmware/logs/`. Look through it before you post it: it contains your computer's user name and your keyboard's chip ID.

On a keyboard that already runs Vial, 1 goes back to Lofree's firmware and 2 changes to the released version. It needs your backup of Lofree's firmware in `firmware/stock/`. Changing versions can reset the layout saved in Vial, so save it to a file first.

The image is this repository's source at tag `v0.2.0`, and building it yourself gives the same bytes ([BUILDING.md](BUILDING.md)). The source on `main` can be newer than the image: the installer offers only what has been tested on a keyboard.
