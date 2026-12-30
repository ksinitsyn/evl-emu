# CLAUDE.md

## Project Overview

Envisalink (EVL) emulator for the DSC IT-100 serial module, so Home Assistant's
`envisalink` integration can use the panel over TCP.

## Layout

| File | Holds |
|---|---|
| `evl-emu.py` | Entry point: serial port, listening socket, process startup |
| `links.py` | Byte-level serial and socket readers/writers |
| `handlers.py` | Translation between panel messages and EVL commands; arm options |
| `codes.py` | Message codes, checksum framing, log redaction |
| `zone_state.py` | Zone open/closed state and EVL timers |
| `it100_protocol.py` | Separate protocol helper library, used only by `test_panel.py` |

## Running

```bash
pip install pyserial
python3 evl-emu.py --debug --console
```

- Serial port: `EVL_SERIAL_PORT`, else `/dev/it100`, else `/dev/ttyUSB0`.
- Listens on `0.0.0.0:4025`. Logs to `~/evl-emu.log`.
- It opens a local serial port only; there is no TCP/ser2net mode in the bridge.
  `test_panel.py <host>` does talk to a ser2net port.

## Tests

```bash
python3 -m unittest test_bridge
```

No serial port or network needed. The processes rely on `fork` (Linux).

## Rules

- Never log codes or passwords: pass client messages through `codes.redact`.
- Client login is not checked: any client on the network is accepted.
- Tested on the Pi's Python 3.9.
