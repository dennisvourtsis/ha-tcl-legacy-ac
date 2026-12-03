"""Local client for TCL air conditioners with the older BroadLink (0x4E2E) Wi-Fi module.

The module authenticates like any BroadLink device and then passes TCL UART
frames through to the indoor unit (command 0x6a, payload = 2-byte LE length +
frame). Frames start with 0xBB and end with an XOR checksum.

Status frame (BB 01 00 03 0F ..., 21 bytes):
  byte 7 : bits0-3 mode, bit4 power, bit5 display, bit6 eco, bit7 turbo
  byte 8 : bits0-3 set-point - 16, bits4-6 fan (0 auto, 1 low, 2 medium, 3 high)
  byte 9 : bit2 health (bits 3 and 5: unknown features, preserved)
  byte 10: bit5 horizontal swing, bit6 vertical swing
  byte 17-18: room temperature (raw / 374 = degF)
Sleep and quiet (mute) are accepted by the unit but not reported back.

Set frame (BB 00 01 03 1D ..., 35 bytes):
  byte 7 : bit2 power, bit5 beep, bit6 display, bit7 eco
  byte 8 : bits0-3 mode, bit4 health, bit5 (unknown, preserved), bit6 turbo, bit7 quiet
  byte 9 : 0xF0 | (31 - set-point)
  byte 10: bits0-2 fan, bits3-5 = 7 vertical swing
  byte 11: bit3 horizontal swing, bit7 (unknown, preserved)
  byte 19: bit0 sleep
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from functools import reduce
import struct
import threading

import broadlink

from .const import (
    DEVTYPE,
    MAX_TEMP,
    MIN_TEMP,
    SET_FAN,
    SET_MODE,
    STATUS_FAN,
    STATUS_MODE,
)

STATUS_REQUEST = bytes([0xBB, 0x00, 0x01, 0x04, 0x02, 0x01, 0x00])


class TclError(Exception):
    """Communication error."""


@dataclass(frozen=True)
class AcState:
    """State of the indoor unit."""

    power: bool
    mode: str | None
    target_temp: int
    fan: str
    room_temp: float | None
    display: bool
    eco: bool
    turbo: bool
    raw: str
    health: bool = False
    vswing: bool = False
    hswing: bool = False
    sleep: bool = False  # not reported by the unit; last value sent
    quiet: bool = False  # not reported by the unit; last value sent
    unk_b9_3: bool = False
    unk_b9_5: bool = False


def _xor(data: bytes) -> int:
    return reduce(lambda a, b: a ^ b, data, 0)


def _with_xor(frame: bytes) -> bytes:
    return frame + bytes([_xor(frame)])


def parse_status(frame: bytes) -> AcState:
    """Decode a status frame (BB 01 00 ...)."""
    if len(frame) < 19 or frame[0] != 0xBB:
        raise TclError(f"Unexpected frame: {frame.hex()}")
    length = frame[4]
    end = 5 + length
    if end < len(frame) and _xor(frame[:end]) != frame[end]:
        raise TclError(f"Bad checksum: {frame.hex()}")
    b7, b8, b9, b10 = frame[7], frame[8], frame[9], frame[10]
    raw_room = (frame[17] << 8) | frame[18]
    room = round(((raw_room / 374.0) - 32.0) / 1.8, 1) if raw_room else None
    return AcState(
        power=bool(b7 & 0x10),
        mode=STATUS_MODE.get(b7 & 0x0F),
        target_temp=(b8 & 0x0F) + 16,
        fan=STATUS_FAN.get((b8 >> 4) & 0x07, "auto"),
        room_temp=room,
        display=bool(b7 & 0x20),
        eco=bool(b7 & 0x40),
        turbo=bool(b7 & 0x80),
        raw=frame.hex(),
        health=bool(b9 & 0x04),
        vswing=bool(b10 & 0x40),
        hswing=bool(b10 & 0x20),
        unk_b9_3=bool(b9 & 0x08),
        unk_b9_5=bool(b9 & 0x20),
    )


def build_set(state: AcState, beep: bool = True) -> bytes:
    """Build a 35-byte set frame from a desired state."""
    cmd = bytearray(35)
    cmd[0:5] = bytes([0xBB, 0x00, 0x01, 0x03, 0x1D])
    b7 = 0
    if state.power:
        b7 |= 0x04
    if beep:
        b7 |= 0x20
    if state.display:
        b7 |= 0x40
    if state.eco:
        b7 |= 0x80
    cmd[7] = b7
    b8 = SET_MODE.get(state.mode or "auto", 0x08)
    if state.health:
        b8 |= 0x10
    if state.unk_b9_3:
        b8 |= 0x20
    if state.turbo:
        b8 |= 0x40
    if state.quiet:
        b8 |= 0x80
    cmd[8] = b8
    temp = max(MIN_TEMP, min(MAX_TEMP, int(state.target_temp)))
    cmd[9] = 0xF0 | ((31 - temp) & 0x0F)
    cmd[10] = SET_FAN.get(state.fan, 0x00) | (0x38 if state.vswing else 0)
    cmd[11] = (0x08 if state.hswing else 0) | (0x80 if state.unk_b9_5 else 0)
    if state.sleep:
        cmd[19] |= 0x01
    cmd[34] = _xor(cmd[:34])
    return bytes(cmd)


class TclLegacyAc:
    """Blocking client; call from an executor."""

    def __init__(self, host: str, mac: bytes, timeout: int = 5) -> None:
        self.host = host
        self.mac = mac
        self.beep = True
        self._timeout = timeout
        self._dev = None
        self._lock = threading.Lock()
        self._sleep = False
        self._quiet = False

    def _connect(self):
        dev = broadlink.gendevice(DEVTYPE, (self.host, 80), self.mac)
        dev.timeout = self._timeout
        dev.auth()
        self._dev = dev

    def _passthrough(self, frame: bytes) -> bytes:
        payload = struct.pack("<H", len(frame)) + frame
        last_err: Exception | None = None
        for _attempt in range(2):
            try:
                if self._dev is None:
                    self._connect()
                resp = self._dev.send_packet(0x6A, payload)
                err = struct.unpack("<H", resp[0x22:0x24])[0]
                if err:
                    raise TclError(f"Device error {err:#06x}")
                dec = self._dev.decrypt(resp[0x38:])
                size = struct.unpack("<H", dec[:2])[0]
                return bytes(dec[2 : 2 + size])
            except Exception as exc:  # noqa: BLE001 - reconnect on any failure
                last_err = exc
                self._dev = None
        raise TclError(str(last_err))

    def _decorate(self, state: AcState) -> AcState:
        if not state.power:
            self._sleep = self._quiet = False
        return replace(state, sleep=self._sleep, quiet=self._quiet)

    def get_state(self) -> AcState:
        with self._lock:
            return self._decorate(parse_status(self._passthrough(_with_xor(STATUS_REQUEST))))

    def set_state(self, state: AcState) -> AcState:
        with self._lock:
            reply = self._passthrough(build_set(state, self.beep))
            self._sleep, self._quiet = state.sleep, state.quiet
        try:
            return self._decorate(parse_status(reply))
        except TclError:
            return self.get_state()

    def update(self, current: AcState, **changes) -> AcState:
        return self.set_state(replace(current, **changes))


def discover(host: str) -> tuple[bytes, int]:
    """Return (mac, devtype) of the BroadLink module at host."""
    dev = broadlink.hello(host, timeout=5)
    return bytes(dev.mac), dev.devtype
