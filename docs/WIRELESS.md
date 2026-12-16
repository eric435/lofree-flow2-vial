# Wireless: the radio module's serial protocol

Bluetooth and 2.4 GHz both go through **one serial link to one radio module**, a Freqchip FR8003A. The main MCU sends it HID reports and one-byte commands; the module does all the radio work with its own firmware, which this project leaves alone. So a QMK build keeps both wireless modes by speaking the same serial protocol. The driver is [`radio.c`](../vial/keyboards/lofree/flow2/radio.c), confirmed on the keyboard in both modes (Bluetooth pairing included) on 2026-12-15.

Decoded from the stock firmware (`3075b0fa…`; addresses below) and from traffic logged on a keyboard running stock. The protocol is the one in a public GPL-2.0 QMK driver for Westberry-based boards ([`emolitor/qmk_modules`, `westberry_wireless`](https://github.com/emolitor/qmk_modules/tree/HEAD/westberry_wireless), written for a CH582F module), whose command names `radio.c` follows; that driver was a reference only.

## The link

UART3, C10 TX / C11 RX, AF7, **115200 baud** 8N1 (stock's UART set-up is at `0x080094F8`, called with 115200 from `0x08002250`). Which pin is TX was taken from the usual mapping and is confirmed by the working build.

Every packet except the ACK ends in a checksum: the sum of the bytes before it, mod 256. The receiver answers `61 0D 0A`; the sender resends if that doesn't come. Stock and this driver give up after 40 tries.

## Keyboard → module

| Packet | Meaning |
|---|---|
| `A1` + 8 | Keyboard report (boot format) |
| `A2` + 14 | NKRO bitmap |
| `A3` + 2 / `A4` + 1 | Consumer (media) / system keys |
| `A6` + 1 | Command, table below |
| `A7 80` / `A7 81` | Mac / Windows base layer in use: `80` at start-up and on the Mac layers, `81` on the Windows layers (`win_*` boards only). What the module does with it is not decoded. This build sends them as stock does |
| `A8` + 5 | Mouse |
| `A9` + length + name | Bluetooth name, before pairing, without an end byte: `A9 10` + `Flow2-100@Lofree` on the 100-key boards, `A9 0F` + `Flow2-84@Lofree` / `Flow2-68@Lofree` on the others, as each board's stock (v14 84-key image, `0x0800D22E`). Bluetooth 4 and 5, which no keymap uses: `Flow2@Lofree BT4` / `BT5` |
| `AA` + 12 + 4 | Identity check, below |
| `AB`, `AC`, `AD` | 2.4 GHz pairing: manufacturer, product (`Flow2@Lofree`, UTF-16), USB ID `8D 38` + the board's product ID (`27 00` on the Mac 100-key) |
| `AF 61` + length + data | Raw HID reply through the dongle (not used by this build) |

The 15-character names and the other boards' product IDs (`03 00`, `02 00`, `01 00`) were read from Lofree's v14 images and are built, never sent by a keyboard. The Mac 100-key board's bytes are unchanged from the tested image.

| Command `A6 xx` | Meaning |
|---|---|
| `11` | Use USB (wired or off; also "give up" after a failed connect, and before low-battery sleep) |
| `31`–`35` | Bluetooth 1–5 (the keymap has 1–3, as stock's manual) |
| `30` | 2.4 GHz |
| `51` / `52` | Pair / forget pairing |
| `53` | Ask the battery level |
| `62` | Stock's Fn + Left Shift + 2. Effect unknown (a similar driver for other Westberry boards calls it forced pairing, for factory use). Sent by the `FORCE_PAIR` key; built, not confirmed |
| `55`, `57` | Bluetooth / 2.4 GHz module sleep on (sent at start-up) |
| `64`, `65`, `66` | Charging, unplugged, full |
| `70` | Ask the module's version |
| `9E` / `FF` | Sent by stock right after selecting Bluetooth / 2.4 GHz (`0x08003D50`). Purpose unknown; this build sends them too |

**Pairing** (Fn + 1–4 held 3 s): Bluetooth gets select, `A6 52`, `A9` name, `A6 51`; 2.4 GHz gets select, `AB`, `AC`, `AD`, `A6 52`, `A6 51`. Bluetooth pairing is confirmed on the keyboard; pairing a new 2.4 GHz dongle with this build is not.

## Module → keyboard

| Packet | Meaning |
|---|---|
| `5A` + 1 | Lock lights (bit 0 Num, 1 Caps, 2 Scroll) |
| `5B` + 1 | Link: `31` pairing, `32` connected, `33` disconnected, `35` reconnecting, `36` rejected, `37` not paired |
| `5C` + 1 | Battery, % (the module measures it) |
| `5D` + 1 | Module version byte |
| `60` + 1 | Computer suspended or awake (`60 01` seen when it was awake). This build acknowledges it and ignores it |
| `61 0D 0A` | ACK |
| `AF 60` + length + data | Raw HID request through the dongle (acknowledged and ignored here) |

## The identity check (`AA`)

Both directions: `AA` + 12-byte ID + 4-byte nonce + checksum. The ID is scrambled by adding one key byte to each byte; the key is the CRC-8 (polynomial `0x19`, start 0) of the nonce, plus `0x19`. No secret is involved. From the keyboard, the ID is the WB32's unique ID (`0x1FFFF204`) and the nonce is the uptime in ms.

Stock sends one `AA` per connection, 1–21 s (random) after "connected". It accepts any reply, and only acts on a missing reply if the module's version byte is above `0x36` (then it drops the next report once). On the measured module:

- the version byte is `0x01`, so that rule never applies;
- **the module never sent an `AA` back**, and withholding `AA` changed nothing over 70 s on Bluetooth and 5 minutes on 2.4 GHz.

So `AA` looks optional. This build sends it anyway, as stock does, in case the module has a longer timer.

## Measured on a keyboard running stock (2026-12-15)

- Start-up: `A6 70` (version), `A6 11` (USB), `A6 55`, `A6 57`, `A7 80`, then `A6 66` (charged) at 3.1 s.
- Bluetooth 1: `A6 31` (sent twice: the first got no ACK in time), `A6 9E`; radio `5B 35` (reconnecting), then `5B 32` (connected) 0.58 s after the first command.
- 2.4 GHz: `A6 30`, `A6 FF`; `5B 35`, `5B 32`, then `60 01` (computer awake).
- Stock asks the battery (`A6 53`) about once a second.
- **"Connected" only means the module reached the host radio.** In one 2.4 GHz run it said connected but nothing typed: macOS was waiting for the owner to allow the dongle as a new accessory. That run had no `60 01`, so `60 01` may be the better sign that the computer is listening (one run each).

Raw logs are not published: they contain the chip IDs.

## This build's driver

- Everything runs in the main loop; the UART's buffers are interrupt driven. Writes never block (QMK's `uart_transmit()` would block for ever if the module stopped), so the keyboard keeps working without its radio.
- A queue of 40 packets. When it is full, new key reports are not queued; the driver notes that the current key state must be sent again. When the link is selected again (slider, device key, a key press after giving up, a lost connection) and more than 8 packets are waiting, the backlog is dropped and the current key state is sent instead, so old presses never come out late.
- Link handling as stock: a connect attempt gives up after 10 s, pairing after 60 s (then `A6 11`); the next key press tries again. A lost connection is looked for again at once.
- Battery: asked every 1 s while not idle, once the module has answered the version request; counted only after two replies in a row, both 0–100.
- The slider decides between USB and wireless; QMK's own output-selection and Bluetooth-profile keycodes (`OU_*`, `BT_*`) are swallowed and do nothing.
- **Not supported:** Vial or VIA through the 2.4 GHz dongle (`AF` raw HID). Use the cable.

## The slider

The slider doesn't choose between Bluetooth and 2.4 GHz; Fn + 1–4 does, and the choice is saved (in the Vial settings block, as a keyboard-level value). Positions: [HARDWARE.md](HARDWARE.md#slider-and-power).

## Related

- An updater project for the radio firmware on a 68-key Flow 2 (same chip family): [jonasgunklach/lofree-flow2-macos-ota](https://github.com/jonasgunklach/lofree-flow2-macos-ota). Not used here.
- [sameid/samkey84](https://github.com/sameid/samkey84): QMK on an 84-key Flow 2, wired only; its matrix differs from the 100-key's.
- Another board's driver that uses `B3`/`B4` for a radio carrier test: [Nut65](https://github.com/MoonZhe/Nut65/blob/HEAD/vial/keyboards/linker/wireless/module.c).
