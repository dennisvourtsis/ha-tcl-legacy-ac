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

One `climate` entity: off / cool / heat / dry / fan only / auto, set-point 16–31 °C
(1 °C steps), fan auto + speeds 1–5, room temperature. Polled every 30 s.

## Status / limitations

- Tested on: Sanyo-branded TCL unit KRV-18TDAA (heat mode, set-point, fan auto).
- Swing, eco, turbo, sleep and timers are not controlled yet (every command sends
  swing off).
- The module also keeps working with the Intelligent AC app.

Reports with your model and the `raw_status` attribute are welcome.

## License

MIT
