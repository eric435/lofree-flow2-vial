# Touch bar

The strip above the arrow keys is its own chip that reports where a finger is. Stock firmware hard-wires it to volume (brightness with Fn). This build drives it with its own driver, [`touch.c`](../vial/keyboards/lofree/flow2/touch.c), and shows it in Vial as a **knob** right of the keys.

**Status (2026-12-15, `TOUCH_MODE=3`):** confirmed on the keyboard: slides, tap, and the on/off key. The status page counted 1077 frames with 0 errors, and the bar acknowledged the start-up command `80 00 65`. Not yet confirmed: a touch postponing idle sleep, and the behaviour around deep sleep (`80 0A 65`).

## In Vial

| Action | In Vial | Default |
|---|---|---|
| Slide up | Encoder 0, clockwise | Volume up; Fn: brightness up |
| Slide down | Encoder 0, counter-clockwise | Volume down; Fn: brightness down |
| Tap | The key between the knob's arrows: the bottom row's column 7, which has no switch: matrix (5,7), or (4,7) on the 68-key board | Nothing (`KC_NO`) |

Set them per layer like any key; `KC_TRNS` falls through to the layer below (QMK looks up encoder turns through the active layers as it does keys). Vial has no separate "click" for a knob: a knob's push is drawn as an ordinary key next to it, which is what the tap is here.

The **Touch bar** keycode (Vial, User tab) turns the bar off and on. It isn't saved: the bar is on after every start.

"Up" is the direction that turned the volume up on stock: the position *falling*. Which physical end is position 1 hasn't been checked.

**Every step and tap is one whole press and release**, so nothing can be left held. Tap-hold keys (`LT`, `MT`), one-shot keys, and anything that depends on how long a key is held won't behave as on a real key. A slide sends one turn per stock step, about 19 over the full length of the bar; a one-shot action such as Cmd + Tab fires on every step.

**Modifier layers** (a different action with Ctrl, Option or Cmd held) aren't built in. Two ways with Vial's own tools: put the actions on a layer and hold that layer's key (Fn already works this way), or add a **Key Override** (for example Cmd + Volume Up → Cmd + Right). A turn goes through the same keycode processing as a key, so the override should apply; not tried.

## Gestures

- **Slides** use stock's own step logic (`0x08004E40`, transcribed): a rising position steps down, a falling one up; a one-position move counts towards the direction but doesn't step; four reports against the direction turn it round. A new contact starts from position 0.
- **A tap** is a contact of 20–650 ms that stays within 7 positions (thresholds measured by [Flow2Studio](https://github.com/BagaT2K/Flow2Studio), MIT, on a Flow 2 68). A contact ends after 49 ms without a report (stock's gap). A contact already going in the first 500 ms after start-up is never a tap.
- **While the tap key holds something on the current layer**, a slide only starts stepping once the finger has moved more than 7 positions, so a wobbly tap stays a tap. With the tap key empty, slides step exactly as stock.

## On the wire

UART1: PA9 TX, PA10 RX (pull-up), AF7, **9600 baud** 8N1, interrupt priority 12 (below the hang timer).

Frames from the bar are 3 bytes: type, data, end (`e` or `\n`). From stock's parser (`0x08002F80`):

| Type | Data | Meaning |
|---|---|---|
| `f` | 1–50 | The finger's absolute position. Stock answers `a\r\n` |
| `0x80` | ? | A message from the bar, meaning unknown. Stock answers `a\r\n` |
| `a` | `\r`, end `\n` | The bar's answer to a command |

Commands to the bar are `80 xx 65`, resent every 50 ms until it answers (`0x08003040`; stock tries for ever, this build gives up after 40 tries, 2 s):

| Command | When (stock address) |
|---|---|
| `80 00 65` | Bar on: at start-up (`0x08005254`), after the on/off key, after waking the bar |
| `80 FF 65` | Bar off (the on/off key; `0x080042F8`, `0x080043B4`) |
| `80 0A 65` | Before deep sleep (`0x08003990`); then up to 1 s for the answer and the pins parked as inputs with pull-up |

The parser accepts only those types and ends. A frame cut off for 100 ms is dropped; a wrong end byte is looked at again as the start of a frame; positions outside 1–50 are counted and ignored.

**Not known:** what `80 0A 65` does inside the bar; whether the bar resends when it gets no answer; whether it sends anything before `80 00 65` (in listen-only mode it did send positions without ever being commanded: 815 frames, 0 bad, 0 `0x80` messages); and whether a touch on a sleeping bar could wake the keyboard (PA10 is EXTI line 10, not a wake line).

## Driver design

- `touch_task()` runs in the main loop (`housekeeping_task_kb`): it reads at most 48 bytes per pass, parses frames, ends contacts, resends commands. It never blocks and never touches the matrix pins, the radio's UART3 or the DFU paths. The raw-matrix DFU hatch reads `raw_matrix`, which touch events never reach.
- Gestures go into an 8-entry queue. QMK's encoder code (`ENCODER_DRIVER = custom`, no pins) calls `encoder_driver_task()`, which takes one event per main-loop pass: a turn with `encoder_queue_event()`, or a tap as `action_exec()` press, 5 ms, release at that position (`TOUCH_TAP_ROW`, `TOUCH_TAP_COL` in `touch.h`). Each turn waits `ENCODER_MAP_KEY_DELAY` (5 ms) twice.
- With the bar on, a touch counts as activity for the idle sleep (`last_encoder_activity_trigger()`).
- Writes to the bar never wait: a whole command goes into the UART's output queue or none of it.

### TOUCH_MODE stages

The driver was brought up in stages so that each could be checked on the keyboard with the least risk. Set with `TOUCH_MODE=n ./build.sh` (default 3).

| Mode | Adds | On the keyboard |
|---|---|---|
| 1 | Receive and count only. Sends nothing to the bar, no events. PA9 left as an input | Confirmed: the read path and the step and tap counting |
| 2 | Answers each frame with `a\r\n`, sends the commands above | Skipped: 3 differs only by sending events on |
| 3 | Slides and taps go to the keymap | Confirmed |

Steps and taps are counted in every mode, so mode 1 already shows on the status page what mode 3 would do.

## Status page counters

[tools/radio_status.html](../tools/radio_status.html), section *Touch bar* (raw HID `02 F5`, `touch_status()`): mode, on/off, last frame, positions received, `0x80` messages, answers from the bar, bytes thrown away, positions outside 1–50, line errors, steps up / down (*up* = position falling = clockwise = volume up), taps, events dropped, answers sent, commands sent (with resends), last command and whether the bar answered, and the bar's power state.

## Owner test

1. Cable in, wired: every key types; both DFU shortcuts work.
2. Status page, *Touch bar*: mode 3; *Commands sent* ≥ 1; *Last command* `80 00 65: answered` (or `no answer, gave up` after 40: also acceptable, slides still work); *Answers sent* climbs while you touch the bar.
3. Slide up slowly: the volume goes up one step per stock step; down: down. Fn + slide: brightness. Holding another key while sliding doesn't disturb it.
4. In Vial set the knob's middle key to a letter on layer 0. Tap the bar: the letter appears once. A slow, wobbly tap gives the letter, not a volume step. With the key empty, a tap does nothing.
5. Set the knob on layer 0 to Left/Right and on layer 1 to something else: slides follow the layer (Fn held = layer 1).
6. Assign *Touch bar* to a key: press it, slides and taps stop; press again, they work. After a restart it is on.
7. (Not yet confirmed) Unplug, wireless: touch or slide the bar every 20 s for a minute: it must not sleep. Then leave it 60 s: it sleeps. Touching the sleeping bar does not wake it (expected).
