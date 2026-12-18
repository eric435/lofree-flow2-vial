# Agent guide: Vial on a Lofree Flow 2

You are helping the **owner** of a Lofree Flow 2 put this Vial firmware on their keyboard, or change it. The keyboard is usually the only one they have, it has no reset button (on wireless it runs from its battery; on wired, unplugging cuts its power, which restarts the firmware but never enters the bootloader), and the only way to write it is its ROM DFU bootloader, which the firmware must be able to reach. Every step keeps a working way back to DFU mode and to their stock firmware.

## Guardrails

These hold in every task.

1. **All flash access goes through `flow2.py`** (`install`, `backup`, `identify`, `flash`, `restore`). It reads back every write and restarts the keyboard only on a matching hash. Read-only `wb32-dfu-updater_cli --list` is fine. **Never** use `-t` / `--toolbox-mode`: it can erase the whole flash. **Never** `make …:flash` or `qmk flash` in the vial-qmk checkout: they write with none of `flow2.py`'s checks.
2. **The owner approves each write.** Before any `flash` or `restore`, show them the image path, its SHA-256, the changed ranges `flow2.py` prints, what this stage proves, whether the image has been on a keyboard before (`flow2.py` says `known as`; of the current source's builds only `mac_100` has), and whether it will reset their Vial keymap (any change to the shared files or to the variant's own folder under `vial/keyboards` does). Pass `--yes` only after they say yes in chat for that write. The installer (`python3 flow2.py`, or `install`) asks with a menu and needs a terminal: the owner runs it. Its details are in `firmware/logs/`.
3. **The owner does the physical steps.** You can't press keys or move the slider. Ask them to enter DFU mode (cable in, slider on **wired**, Fn + Left Shift + Esc), to type tests, to read the status page, and to report what they see. Wait for their answer.
4. **Back up first.** No write before `firmware/stock/` holds a dump that `flow2.py backup` made (two matching reads) and `identify` has run. Ask the owner to copy the dump off the computer. The `--stock` dump must be from the keyboard that is on the cable: `flow2.py` reads the keyboard before writing and refuses another board. Pass `--allow-unknown-device` only to write again to the same keyboard after a write that failed, and only with the owner's yes.
5. **Firmware files stay local.** Dumps and builds (`.bin`, `.elf`) are git-ignored. Commit source, scripts, docs and hashes only. Never commit radio logs or installer logs: they contain chip IDs.
6. **Keep every DFU path working** ([docs/SAFETY.md](docs/SAFETY.md)): the keymap's `QK_BOOT`, the raw-matrix Esc + Left Shift hatch, bootmagic with the cable in, the hang timer and the fault handlers. Don't touch the matrix pins, C15, B7 or the last word of RAM for anything else.
7. **Static comparison before proposing an image.** Run `python3 tools/compare_images.py <last hardware-proven .elf> <new .elf>`. Every DFU-critical function must be *identical* or *address-only*; explain every *DIFFERS* to the owner line by line. `deep_sleep` must have one caller. The image must be ≤ 65,536 bytes. The tool checks the last two and exits 1 while anything is left to read. The baseline for a Mac 100-key board is the `.elf` of the tested `mac_100` build ([docs/BUILDING.md](docs/BUILDING.md#static-comparison-against-the-last-tested-build)): the owner gets it by building the unchanged source of tag `v0.2.0` with the documented toolchain and checking the hash. If the hash differs, or the board is any other one, there is no hardware-proven baseline: say so plainly and don't call the result "the gate passed". Before a first flash, dump the keyboard (`backup --name …`) to see what it actually runs.
8. **Stage the flashes.** Stage 0: `restore` (proves write and readback). Then the smallest change that proves the next thing; a listen-only or no-op version of a feature before the version that acts. After each stage the owner checks every key and both DFU shortcuts before anything else.
9. **No long emulator loops.** `tools/emulate_vial.py` (15 s) is a smoke test. Don't write or run emulators that take minutes, and don't treat an emulator pass as evidence about sleep, USB, the radio or the touch bar: the emulator steps over `wfi` and passed three sleep builds that failed on the keyboard. Use the black box and the status page on the real keyboard instead.
10. **A failed or interrupted write means stop.** Tell the owner to leave the cable in and the slider alone, and not to restart it: on wired, pulling the cable cuts the power, and a half-written image would start. Then run the same `flash` again or `restore`.
11. **Say what is confirmed and what isn't.** Only the items in the status table in [docs/STATUS.md](docs/STATUS.md) marked confirmed are confirmed. Label everything else as built, emulated, or not done.

## Steps: putting the published image on a keyboard

For a `mac_100` board with the known stock firmware, the short way is [docs/INSTALL.md](docs/INSTALL.md): the owner runs `python3 flow2.py`. The steps below are for building it, or for another board.

1. **Back up and identify.** Owner in DFU mode; `python3 flow2.py backup`. It must print a `BOARD:` line: that is the variant to build. On `UNKNOWN board`, stop and read [docs/VARIANTS.md](docs/VARIANTS.md#adding-a-board) with the owner. For `mac_84` it must also print `MATCHES`: then the owner may go on, as the first; on `DOES NOT MATCH`, stop ([docs/VARIANTS.md](docs/VARIANTS.md#the-mac-84-key-board-predicted)). With any other `BOARD:` line but no `KNOWN: STOCK`, or with any `win_*` board (none is tested on a keyboard yet), read [docs/FLASHING.md](docs/FLASHING.md#2-identify) with the owner first and tell them plainly that they would be the first; go on only if they say so. On an empty dump, stop: read protection may be on; don't try to work around it.
2. **Set up and build.** `./setup.sh`, then `./build.sh <variant>`. Compare the hash with the variant's in [docs/VARIANTS.md](docs/VARIANTS.md#builds). If it differs (another toolchain, say), compare it with a published build's `.elf` if the owner has one, or treat it as a new image under guardrail 7. Never flash an image built for another variant than the dump's; `flow2.py` refuses it.
3. **Stage 0:** `restore`, with approval.
4. **Flash** the image, with approval. Then the checks in [docs/FLASHING.md](docs/FLASHING.md#after-flashing), in order.

## Steps: changing the firmware

1. Read [docs/SAFETY.md](docs/SAFETY.md) ("Adding a feature safely") and the doc for the area ([docs/SLEEP.md](docs/SLEEP.md), [docs/TOUCHBAR.md](docs/TOUCHBAR.md), [docs/WIRELESS.md](docs/WIRELESS.md)).
2. Use the stock firmware as the map for hardware behaviour: [docs/STOCK-NOTES.md](docs/STOCK-NOTES.md). Disassemble the owner's dump with `arm-none-eabi-objdump -D -b binary -m arm -M force-thumb --adjust-vma=0x08000000`. Addresses there are valid only for stock `3075b0fa…`.
3. Build, run the gate (guardrail 7) against the `.elf` of the image now on the keyboard, and run `tools/emulate_vial.py` once.
4. Write down for the owner: what changed, the comparison result, the size, the hash, what the stage proves, the test steps, and the recovery if it fails (which image to flash back).
5. Flash with approval; the owner tests; read the black box on the status page.
6. Update the docs and the status table in `docs/STATUS.md` with what was **confirmed on the keyboard**, and add a tested image's hash to `KNOWN_IMAGES` in `flow2.py` only after that.
7. To offer a tested image through `install`: publish it as a release, then change `RELEASE_TAG`, `RELEASE_SHA` and [docs/INSTALL.md](docs/INSTALL.md) together.

## Reference

| File | Use it for |
|---|---|
| `README.md` | Short introduction for keyboard owners: keep it short and in plain words |
| `docs/STATUS.md` | Status table, known issues, keys, files, licence details |
| `docs/INSTALL.md` | Owners of a Mac 100-key board: install the released image without building |
| `docs/VARIANTS.md` | The boards, what is tested on which, current hashes, adding a board |
| `docs/TESTING.md` | Testers of any Flow 2: the two stages, who needs a go-ahead, the issue forms |
| `docs/FLASHING.md` | Back up, flash, checks, recovery table, manual commands |
| `docs/BUILDING.md` | Setup, build, `BUILD_ID`, `TOUCH_MODE`, the checks |
| `docs/SAFETY.md` | DFU routes, the static gate, adding features |
| `docs/UPSTREAM-DIFFERENCES.md` | What differs from stock QMK and Vial; add to it with every such change |
| `docs/SLEEP.md` | Sleep design, gates, black box, owner tests |
| `docs/TOUCHBAR.md` | Touch bar protocol, driver, owner test |
| `docs/WIRELESS.md` | Radio protocol |
| `docs/HARDWARE.md` | Pins, power facts |
| `docs/STOCK-NOTES.md` | Stock addresses |
| `docs/LESSONS.md` | What failed before, and why |

Tools: `wb32-dfu-updater_cli`, the Arm GNU toolchain, Python 3; `unicorn` in a venv for the emulator (`python3 -m venv .venv && .venv/bin/pip install -r tools/requirements.txt`).
