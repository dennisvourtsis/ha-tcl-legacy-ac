# TCL Legacy AC (BroadLink 0x4E2E) for Home Assistant

Local control of TCL (and TCL-built, e.g. some Sanyo-branded) split air conditioners
fitted with the **older BroadLink Wi-Fi module** — the one that:

- reports BroadLink device type **0x4E2E**
  (Home Assistant's BroadLink integration says `Unsupported device: 0x4e2e`),
- opens a **`BroadlinkProv`** hotspot in setup mode,
- was used with the older *Intelligent AC* / TFIAC apps,
- e.g. board **WBC05GB1**, module **BroadLink 3303-SBSL**.

No cloud, no app account, no hardware changes.

## How it works

The module authenticates like any BroadLink device and then simply passes
TCL UART frames through to the indoor unit (BroadLink command `0x6a`,
payload = 2-byte little-endian length + frame). The frames are the same TCL
serial protocol used by the ESPHome TCL projects (`0xBB` header, XOR checksum):

- status request `BB 00 01 04 02 01 00 BD` → status frame (mode, power, set-point,
  fan, room temperature)
- 35-byte set frame (`BB 00 01 03 1D …`) for power / mode / set-point / fan.

## Installation

HACS → ⋮ → Custom repositories → add `https://github.com/dennisvourtsis/ha-tcl-legacy-ac` (category *Integration*) →
install **TCL Legacy AC** → restart Home Assistant.
Manual: copy `custom_components/tcl_legacy_ac` into your `config/custom_components`.

## Setup

1. Get the module onto your Wi-Fi (2.4 GHz). Either:
   - with an older *Intelligent AC* Android app version (e.g. 1.0.11), or
   - press the module's button until the `BroadlinkProv` hotspot appears, join it
     from a computer and run
     `python -c "import broadlink; broadlink.setup('SSID', 'PASSWORD', 3)"`.
2. Give the module a DHCP reservation in your router.
3. Settings → Devices & services → Add integration → **TCL Legacy AC** → enter its IP.

## Entities

- `climate`: off / cool / heat / dry / fan only / auto, set-point 16–31 °C (1 °C steps),
  fan auto / low / medium / high, swing off / vertical / horizontal / both,
  room temperature. Polled every 30 s.
- `switch`: Eco, Turbo, Health, Sleep, Quiet (mute), Display, Beep.
  - Sleep and Quiet are not reported back by the unit, so they show the last value
    sent from Home Assistant (assumed state) and reset when the unit turns off.
  - Beep is stored in Home Assistant: it chooses whether commands sent from HA make
    the unit beep.

## Protocol notes

Status frame (`BB 01 00 03 0F …`, 21 bytes):

| byte | bits |
|---|---|
| 7 | 0-3 mode (1 cool, 2 fan, 3 dry, 4 heat, 5 auto), 4 power, 5 display, 6 eco, 7 turbo |
| 8 | 0-3 set-point − 16, 4-6 fan (0 auto, 1 low, 2 medium, 3 high) |
| 9 | 2 health |
| 10 | 5 horizontal swing, 6 vertical swing |
| 17-18 | room temperature, raw / 374 = °F |

Set frame (`BB 00 01 03 1D …`, 35 bytes):

| byte | bits |
|---|---|
| 7 | 2 power, 5 beep, 6 display, 7 eco |
| 8 | 0-3 mode (cool 3, heat 1, dry 7, fan 2, auto 8), 4 health, 6 turbo, 7 quiet |
| 9 | `0xF0 \| (31 − set-point)` |
| 10 | 0-2 fan (auto 0, low 2, medium 3, high 5), 3-5 = 7 vertical swing |
| 11 | 3 horizontal swing |
| 19 | 0 sleep |

## Status / limitations

- Tested on: Sanyo-branded TCL unit KRV-18TDAA (all features above).
- "I feel" and timers are not supported.
- The module also keeps working with the Intelligent AC app.

Reports with your model and the `raw_status` attribute are welcome.

## License

MIT
