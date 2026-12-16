# Lessons

Not a history; the few things that would have saved the most time.

## Deep sleep: three failures, then split the problem

Three builds tried to enter STOP mode and **resume in place** (restart the clocks, USB and timers, carry on). All three passed a sleep emulator. On the keyboard one never woke, one got stuck and restarted itself (its reset flags showed it had slept), and one seemed dead even with the cable in.

What was wrong was the method, not one bug:

- **The emulator steps over `wfi`.** It cannot model STOP mode, the regulator, or what the chip's clocks and peripherals look like after it. Passing it said almost nothing about waking. It also took about 8 minutes per run, which encouraged long edit-run loops instead of thinking.
- **Two unknowns were tested at once:** "does it sleep and wake" and "can it carry on afterwards".

What worked:

1. **Enter STOP exactly as stock does.** Stock's sleep core turned out to be ChibiOS-Contrib's WB32 RTC demo `stop_mode_entry()`, regulator blobs and all. Copying a sequence known to work on this chip beats deriving one from the datasheet.
2. **Leave by restarting.** On wake: restore the regulator, note the wake, `NVIC_SystemReset()`. The normal start, already proven, brings everything back. The cost (the waking key is lost) was acceptable to the owner.
3. **Instrument the real chip.** A black box in RAM that a software reset doesn't clear records how far each sleep got, what woke it, and the reset flags. The first working build's black box answered in one test what the emulator never could: 3 sleeps, 0 spurious wakes, reset flags `0x29`.

## A review caught a settings wipe

QMK's bootmagic treats Esc held at start-up as "enter DFU and erase the settings". With restart-on-wake, **pressing Esc to wake the keyboard would be Esc held at start-up**. The first guard assumed what the reset flags would look like after a wake; the real flags (`0x29`, low-power + software + reset pin) differed. A review of the code against the measured flags caught it before it shipped. Now bootmagic counts only with the cable in (DFU mode can't be seen without it anyway), and on the restart after a wake only if the cable woke it.

Lesson: when a rule depends on a hardware value, check it against a measurement, not an assumption, and add a second independent guard.

## Gate on static comparison, not on emulation

Brick-safety is decided by comparing the new image with the last hardware-proven one, function by function, over every function on the paths into DFU, plus the single call site of `deep_sleep` ([SAFETY.md](SAFETY.md)). It takes a second, it is exact about what changed, and it doesn't pretend to model hardware. A short emulator (15 s: boot, keys, DFU routes) is kept as a smoke test; the long radio, lights and sleep emulators were dropped.

## Stage everything

The smallest change per flash, always with the previous image ready: write stock back first to prove the tools; one capability per image; the touch bar in listen-only mode (count frames, send nothing) before it sent the bar a byte or the keymap an event. Listen-only answered a real question cheaply: the bar sends positions even before it has been commanded.

## Measure the board, not the assumption

Some facts only showed up on the keyboard and changed the design:

- With the slider on wireless the keyboard **isn't on USB at all**, so DFU mode, Vial and the status page need the slider on wired. Test procedures had to be reordered (arm a test on wired, slide to wireless, *then* unplug).
- Slider off without the cable **cuts the chip's power**: a recovery that no firmware bug can block, and a reason not to implement "off" in firmware.
- EXTI pending bits **latch on lines that weren't armed**, so "what woke it" must be masked with what was armed.
- The radio module never answered the identity check, and works without it.

## Reading the stock firmware

- Find tiny helpers first (`timer_elapsed` is "read the timer, subtract"); listing every call with the constant it is compared to turns up the timeouts and the state machines.
- Match functions against QMK and ChibiOS source; once the shape matches, the globals and arguments have names.
- USB descriptors identify the firmware family even with strings stripped.
- Record every address with the stock hash it applies to ([STOCK-NOTES.md](STOCK-NOTES.md)).
