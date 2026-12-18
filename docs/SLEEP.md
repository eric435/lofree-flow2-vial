# Deep sleep

On battery in wireless mode the keyboard puts its MCU into STOP mode, and **every wake restarts the chip**. Source: [`sleep.c`](../vial/keyboards/lofree/flow2/sleep.c), the sleep decision in `sleep_task()` in [`flow2.c`](../vial/keyboards/lofree/flow2/flow2.c), and the black box in [`blackbox.c`](../vial/keyboards/lofree/flow2/blackbox.c).

**Status (2026-12-15; idle sleep and key wake again on 2026-12-16 with the v0.1.0 `mac_100` build):** idle sleep and key wake, and low-battery sleep with cable wake, are confirmed on the keyboard. The "Sleep now" key is confirmed too (2026-12-18, v0.2.0). Pairing-timeout sleep is built, not confirmed. How much current sleep saves, and the battery life, are **not measured**.

## Design in short

- **Way in: stock's order.** Stock's sleep core (`0x08002A10`, `0x08002BC0`) is ChibiOS-Contrib's WB32 RTC demo `stop_mode_entry()` (`lib/chibios-contrib/demos/WB32/RT-WB32F3G71-RTC/main.c` in vial-qmk). This build follows it step by step; its two regulator code blobs are byte for byte stock's (`0x0800E04C`, `0x0800E018`).
- **Way out: restart.** After the sleep instruction only the regulator is restored; then the black box notes the wake and `NVIC_SystemReset()` restarts the chip. The normal start brings everything up. No clock restart, no resume in place. That is what made it work: three earlier builds that resumed in place failed on the keyboard ([LESSONS.md](LESSONS.md)).
- **Cost:** the key that wakes it is lost unless it is still held when the keyboard has restarted and the radio link is back. Accepted.

## When it sleeps

Only with the slider on wireless, no cable (C15 low, charger state "unplugged"), and at least 200 ms after the last attempt. Three reasons, as in stock's state machine (`0x08002904`):

| Reason | When | Radio | Wake lines | After the wake restart |
|---|---|---|---|---|
| **Idle** | 60 s without a key (stock reason 0). 60 s is the default: the *Sleep time* key changes it, 30 s or more (the key is not yet confirmed on the keyboard). In `TOUCH_MODE` 3 a touch on the bar also counts as activity (not yet confirmed on the keyboard). The *Sleep now* key skips the wait ([below](#the-sleep-now-key)) | not told | keys, radio, slider, cable | sleeps again after another 60 s idle |
| **Low battery** | level ≤ 3 % and 10 s without a key (stock reason 2: `cmp r9,#3` at `0x0800403E`, `movw #10000` at `0x08004036`) | `A6 11` "use USB" first, as stock (`0x08002850`); waits until it has gone | radio, slider, cable. **Keys can't wake it**: columns not driven, rows not armed, as stock (`0x08002A44`) | if not woken by the cable: stays awake 10 s, then low-battery sleep again, using the level kept in the black box |
| **Pairing timeout** | pairing (Fn + 1–4 held 3 s) gave up after 60 s without a connection | `A6 11` (stock's give-up) | as idle | normal start; it doesn't pair again |

Never with a key held (`raw_matrix` not empty), except for low battery: as on stock, a key held down in a bag mustn't keep it awake there.

**Wired without the cable** has no power, like **off without the cable** ([HARDWARE.md](HARDWARE.md#slider-and-power)), so there is nothing to put to sleep. (Stock has a sleep reason for it, its reason 1; this build's rule is "never on wired".)

**Battery level:** counted only after two radio reports in a row, both 0–100 (the higher one). Before that it is "not known", which is never low, with one exception: the level kept from a low-battery sleep just before this start. That is kept only if this start is the restart after a wake (software reset, not power-on, black box valid and saying *wake*), the sleep was low battery, the cable didn't wake it, and the level was ≤ 3. Two fresh reports above 3 % win; the cable in at any time forgets it.

### The Sleep now key

`SLEEP_NOW`, "Sleep now" in Vial's User tab. It is on no key until you assign it; an Fn combination avoids pressing it by accident. Stock has no such key. **Confirmed on the keyboard** (2026-12-18, v0.2.0).

It is the idle sleep without the wait, not a fourth reason: it makes `housekeeping_task_kb()` say "idle" early, and every gate below still applies. The black box and the status page show it as *idle*.

- **It waits until every key has been up for 250 ms**, in the raw and the debounced matrix. The releases of the shortcut's own keys must reach the computer first, or a key could stay down there; and a bouncing switch would wake the keyboard at once. Then the usual gates: expect up to about 1.5 s from letting go to sleep.
- **Another key press before that takes it back**, and so does moving the slider.
- **Ignored on wired.** On wireless with the cable in, the lights go off but the keyboard doesn't sleep until the cable is out; any key switches them on again.
- **While the radio is searching or pairing**, the lights go off and it sleeps once that has ended (10 s or 60 s at most).
- It wakes like any idle sleep: any key, the radio or the cable, with a restart. After that the normal sleep time counts again.

### What stock does that this build doesn't

Stock asks for a link-timeout sleep after 10 s of failed reconnecting (`0x08003314`, `0x0800347E`, as an immediate reason-0 sleep); this build only sleeps after the 60 s idle time then. Stock's reason 1 (USB transport without the cable, `0x08003464`; slider off, `0x08003B72`; start in USB mode without cable, `0x080039F2`) has no equivalent here. Stock's pairing give-up is a reason-0 sleep, which is what this build's pairing-timeout sleep is.

## The gates before the sleep

In order, all in the main loop:

1. `sleep_task()`: slider on wireless, C15 low, charger "unplugged", 200 ms since the last try; a reason applies; `radio_can_sleep()` (nothing to send, nothing arriving, not connecting); no key held (not for low battery).
2. `touch_ready_to_sleep()`: in `TOUCH_MODE` 2 and 3 it sends the bar `80 0A 65` and waits up to 1 s for the answer, then parks its UART pins (as stock, `0x08003990`). In mode 1 it returns at once.
3. Lights off, then `deep_sleep(reason, level)`. It returns at once if called from an interrupt or with interrupts masked (`IPSR`, `PRIMASK`, `BASEPRI`), or with an unknown reason.

`deep_sleep()` is called from exactly one place (`housekeeping_task_kb`, through `sleep_task`), and `sleep_stop()` holds the only `wfi` besides ChibiOS's idle thread. `tools/compare_images.py` lists every call and every `wfi` in both images, checks both rules in the new one, and exits 1 if either fails ([SAFETY.md](SAFETY.md)).

## The steps

Numbered as in `sleep.c`:

1. EXTI and AFIO clocks on; both reset.
2. Columns open-drain low; rows (the variant's row pins: A0–A4 and C13, without A0 on the 68-key board) pulled up, falling edge (low battery: not done). Radio line C11 pulled up, falling edge. Cable C15 and slider B9, C14 rising edge only, as stock: plugging the cable in wakes it; the slider leaving wireless doesn't. **If anything is active now** (a key, the cable, the slider, the radio sending), it disarms and gives up.
3. `BASEPRI = 0`, then interrupts off with `PRIMASK` (BASEPRI would block the wake-up too).
4. SysTick off.
5. To the 8 MHz internal clock, PLL off, flash cache as stock.
6. All EXTI and NVIC pending bits cleared, and **every other interrupt disabled** in the NVIC (stock only clears pending bits, with a loop that clears almost nothing), so that USB or a timer can't end the sleep at once. The EXTI interrupts (6–10, 16, 33) enabled at priority 6. A second look: if a key or the cable came since step 2, it doesn't sleep and restarts as if woken.
7. `PWR->CR0 = (CR0 & 9) | 0x3B004`, `PWR->CFGR = 0x3B3` (the demo's "STOP LP4 MODE S32KON").
8. Pre-sleep blob, `SLEEPDEEP`, `wfi`.
9. Straight after `wfi`: the post-sleep blob (regulator back to its factory value), `SLEEPDEEP` off, `PWR->CR0` and `CFGR` back as before step 7. Black box: woken, which EXTI lines and NVIC interrupts were pending. `NVIC_SystemReset()`.

USB is left running into the sleep, as stock does; while asleep its interrupt is disabled and can't wake the chip.

## Start-up after a wake

`keyboard_pre_init_kb()` reads the reset flags (after a wake they read `0x29`: low-power + software + reset pin) and `blackbox_init()` decides whether this start is the restart after a wake. That decision is used twice:

- **Esc held at start-up (QMK bootmagic: DFU, and it erases the settings) only counts with the cable in**, and on the restart after a wake only if the cable woke it. Without this, waking the keyboard with Esc would have erased the settings: the real reset flags after a wake differ from what was first assumed ([LESSONS.md](LESSONS.md)).
- The low-battery level kept across the restart, above.

## Black box

This is this project's own diagnostic ([`blackbox.c`](../vial/keyboards/lofree/flow2/blackbox.c)), **not a QMK or Vial feature**: upstream has no record of why a keyboard restarted. It is about 100 bytes of RAM in a section (`.ram0.blackbox`) that the start-up code doesn't clear, checked by a magic number. A software reset keeps it; a power cut (slider off without cable) clears it. Plugging the cable in or sliding to wired doesn't restart the keyboard, so it survives both: plug in and read it **before** switching off.

| Read with | Struct (`blackbox.h`) | Fields |
|---|---|---|
| `02 F3 00` / `02 F3 01` | `blackbox_t`: the run before the last restart / this run | why it ended (nothing, hang, fault, wake), furthest sleep step (`at_t`), reset flags at its start, restarts after a problem, sleeps and spurious wakes since power-on, EXTI lines pending at the last wake, and for a hang or fault the main thread's `pc`/`lr` plus active IRQs or `CFSR`/`BFAR` |
| `02 F3 02` | `blackbox_pwr_t` | reset flags at this start (all bits), `PWR->CR0`/`CFGR` before the sleep, as set, as restored, and at this start |
| `02 F3 03` | `blackbox_sleep_t` | reason and battery level of the last sleep, the low-battery test switch, low-battery starts, low-battery and pairing sleeps since power-on |
| `02 F4 nn` | — | test switch: pretend the battery is at `nn` % (0–20) once the cable is out; `02 F4 FF` turns it off. Accepted only with the cable in |

Other raw HID commands of this build: `02 F2` (slider, radio status, uptime, reset cause, sleeps, last wake lines) and `02 F5` (touch bar counters, [TOUCHBAR.md](TOUCHBAR.md)). All are VIA "get keyboard value" (`02`) with ids VIA and Vial don't use. They answer without Vial's unlock, and `02 F4` changes state although it is a "get" command; none of them reads or sends keys.

**The status page** ([tools/radio_status.html](../tools/radio_status.html), Chrome, Vial closed, cable in, slider on wired) shows all of it.

**Reading "Last woken by":** EXTI pending bits also latch on lines that the sleep didn't arm (measured). The status page therefore counts only the lines armed for the last sleep's reason (from `02 F3 03`) and lists the others as "latched, not armed". Two caveats remain: when several armed lines are pending, which came first isn't known; and the reason shown is that of the last sleep *attempt*, so if an attempt gave up (step 2) after a real sleep of another reason, the mask can be the wrong one. The firmware's own *spurious* counter counts a wake with no key (if armed), slider or cable line pending; a wake by the radio line alone counts as spurious.

## Owner tests

**Before each:** cable in, slider on wired, every key types, Fn + Left Shift + Esc enters DFU mode.

**On wireless without the cable the DFU shortcuts freeze the keyboard on purpose:** they switch the radio light on and wait for the cable (DFU mode can't be seen without it). Nothing else works until the cable goes in or 1 min 34 s have passed: then the keyboard enters DFU mode without the cable and all lights go out (confirmed), and the cable with the slider on wired shows it.

**If it doesn't wake** (keys do nothing for 10 s): plug the cable in. Still nothing: slider on wired or off, unplug, 10 s (cuts the power; the black box is lost), cable in, slider on wired, a DFU shortcut, and flash the last image that worked.

### Idle sleep (confirmed)

1. Unplug, slider on wireless. Type a few words.
2. Leave it 60 s: the lights go out and it sleeps. Wait another 30 s.
3. Press Space, wait 2 s, type `test`. **Expected:** the backlight comes back (the restart) and `test` arrives; the Space is usually lost.
4. Repeat 2–3 a few times.
5. Cable in (don't slide to off), slide to wired, open the status page. **Expected:** *Last run*: woke from sleep, last woken by a key row; *times slept* = the number of wakes; spurious 0 or few.
6. Optional, only if 5 looked right: unplug, wireless, let it sleep, wake it with **Esc**. Expected: no DFU, no freeze, the keys type, the Vial keymap is unchanged.

### Sleep now key

1. Cable in, slider on wired: in Vial, put *Sleep now* (User tab) on an Fn combination, and on a plain key you don't need.
2. Unplug, slider on wireless, type a few words. Press the Fn combination and let go. **Expected:** the lights go out, and it stays dark.
3. Wait 30 s, press Space, wait 2 s, type `test`. **Expected:** backlight back, `test` arrives. Repeat 2–3 five times: the radio was busy a moment before, so a wake by itself (backlight on again without a key) is what to look for.
4. Hold the combination for 5 s. **Expected:** nothing until you let go.
5. Hold Cmd (Ctrl on Windows), tap the plain key, let go of both. After waking it, type `a`: **expected** a plain `a`, no shortcut.
6. Tap the plain key and type on at once: it stays awake.
7. Cable in, wired, status page: *Last sleep* reason idle, *times slept* = the number of wakes, spurious 0 or few, no hang or crash.

### Low-battery sleep (confirmed, with the test switch)

The page can only talk to the keyboard with the slider on wired, so the order matters:

1. Cable in, slider on **wired**, status page connected. Click **Pretend 2 % after unplug**: *Test set: 2 %, takes effect when the cable is out*.
2. Slide to **wireless with the cable still in**.
3. **Then unplug.** Type a few words: they arrive, and the battery light blinks (≤ 5 %). Stop typing. **Expected:** about 10 s later the lights go out and the computer loses the keyboard (the radio was told "use USB").
4. Press keys: nothing (keys don't wake a low-battery sleep, as stock). If it wakes by itself (radio line), it restarts, reconnects, and sleeps again after 10 s: expected.
5. Plug the cable in: it wakes. Slide to wired, status page: *Last sleep* reason low battery, battery 2 %, test switch off; *Last run* woke from sleep, last woken by cable (C15). Unplug and type for 30 s on wireless: it must **not** sleep (the test is off once the cable has been in).

### Pairing-timeout sleep (built, not yet confirmed)

1. Unplug, wireless. Turn Bluetooth off on every computer nearby.
2. Hold Fn + 3 for 3 s (pairs slot 3 and forgets its old pairing: use a slot you don't need). The radio light blinks slowly. Don't touch anything.
3. **Expected:** about 60 s later the lights go out. A key wakes it (restart). Fn + 1 or 2 for your usual slot; type.
4. Cable in, wired, status page: *Last sleep* reason pairing timeout.
