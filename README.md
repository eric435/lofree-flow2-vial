# Vial for the Lofree Flow 2

**Make your Flow 2 work the way you want.** Change any key, program the touch bar, and set your own backlight and sleep timers. Bluetooth and 2.4 GHz still work.

![Setting the backlight timer from the keyboard: the keys flash three times when the time is saved](docs/images/backlight-timer.gif)

**In the video: set the backlight timer to 120 seconds, with no app open.**

1. Double-tap **Cmd**. This opens layer 1 for one key press.
2. Tap the **star** key on the number pad. It is set as the backlight timer key on layer 1.
3. Type **120**, then **Enter**. Three flashes mean "saved".

The double-tap is a Vial tap dance: a single tap or a hold is still a normal Cmd. This is one person's setup. You choose your own keys.

## Why Vial?

[Vial](https://get.vial.today) is a free app to set up your keyboard. It does what VIA does, and more. Your changes work immediately and stay in the keyboard.

| | Lofree firmware + VIA | This firmware + Vial |
|---|:---:|:---:|
| Change keys, layers and macros | ✅ | ✅ |
| **Tap dance:** one key, different actions for tap, hold and double-tap | – | ✅ |
| **Combos:** press keys together for a different action | – | ✅ |
| **Key overrides:** change what a shortcut does | – | ✅ |
| **Touch bar** | Volume and brightness only | Any action, for slide and tap |
| **Backlight timer** (wireless) | 60 seconds | You choose, or always on |
| **Sleep timer** (wireless) | 60 seconds | You choose, from 30 seconds |
| **"Sleep now" key** | – | ✅ |

## Bugs fixed

These problems are in Lofree's firmware for the Mac 100-key board. They are not in this one.

- **Double first letter.** When you pressed two keys at almost the same time, the first letter could appear twice.
- **Wrong key reads.** Lofree's firmware read the keys too quickly, which could cause errors. This one waits longer for a clean signal.
- **One shared key timer.** One timer filtered contact noise for all keys, so one key could delay another. Now each key has its own timer.

## Is it ready for my keyboard?

| Flow 2 model | Status |
|---|---|
| **Mac layout, 100 keys** | ✅ Tested on one keyboard |
| Mac layout, 84 keys | 🧪 Experimental, needs a first tester |
| Windows layout, 100, 84 or 68 keys | 🧪 Experimental, needs a first tester |

The Mac layout has four keys to the left of the space bar. The Windows layout has three.

**Do you have an experimental model?** Start with the [testing guide](docs/TESTING.md). The first stage only reads your keyboard and changes nothing.

## Install it

> [!IMPORTANT]
> This is an unofficial project. You use it at your own risk. The Flow 2 has no reset button, so **do not unplug the keyboard or move its switch during an update**.

### Option 1: the installer (recommended)

For the **Mac 100-key** model, on a Mac. You need [Homebrew](https://brew.sh), a USB cable and a second keyboard.

```bash
brew install wb32-dfu-updater_cli
```

```bash
git clone https://github.com/eric435/lofree-flow2-vial
```

```bash
cd lofree-flow2-vial
```

```bash
python3 flow2.py
```

The installer checks your keyboard, **saves a backup of Lofree's firmware**, and then asks what you want to do. You can do a test run first. Run it again at any time to go back to Lofree's firmware.

➡️ [Installation guide](docs/INSTALL.md), with the checks to do after the install

### Option 2: QMK Toolbox

Download the `.hex` file for your exact model from the [**Releases page**](https://github.com/eric435/lofree-flow2-vial/releases), and follow the instructions there.

QMK Toolbox **does not make a backup** and does not check your model. Get Lofree's original firmware file before you start.

## After the install

1. Connect the cable and set the switch to **wired**.
2. Open [Vial](https://get.vial.today). To unlock it, hold **Esc + Enter**.
3. Find the special keys, such as **Light time**, **Sleep time** and **Sleep now**, in the **User** tab. Put them on any key you want.

To set a timer, press its key, type the seconds, and press **Enter**.

**Good to know**

- The key press that wakes the keyboard from sleep is usually not typed.
- A firmware update can erase your Vial layout. Save it to a file first.
- Some features are new and not fully tested. See [what is tested, and the known issues](docs/STATUS.md).

## Help and more information

- **Something went wrong?** Keep the cable connected and read the [recovery steps](docs/FLASHING.md#when-something-goes-wrong).
- **A question, a bug or an idea?** [Open an issue](https://github.com/eric435/lofree-flow2-vial/issues).
- **Keys and shortcuts:** [how to use it](docs/STATUS.md#using-it) and [the touch bar](docs/TOUCHBAR.md)
- **For developers:** [build it yourself](docs/BUILDING.md), [safety rules](docs/SAFETY.md), [hardware](docs/HARDWARE.md), [all documents](docs)

## Licence

The firmware is GPL; the tools and documents are MIT. [Details](docs/STATUS.md#licence). It contains no Lofree code. This project is not affiliated with Lofree.
