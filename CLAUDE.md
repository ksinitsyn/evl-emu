# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is an Envisalink emulator for DSC IT-100 integration modules. The project enables Home Assistant to integrate with DSC alarm panels via a serial-to-network bridge, emulating the EnvisaLink EVL-4 protocol over IP.

## Development Setup

### Remote Development (Mac ↔ Raspberry Pi)
The project supports remote development where:
- **Hardware**: DSC panel connected to Raspberry Pi via USB serial (/dev/ttyUSB0)  
- **Development**: Code runs on Mac connecting to Pi's serial port over network
- **Connection**: Uses ser2net on Pi + direct TCP connection from Mac

### Pi Setup (Hardware Connection)
1. **Install ser2net**: `sudo apt install ser2net`
2. **Configure ser2net** (`/etc/ser2net.yaml`):
```yaml
%YAML 1.1
---
connection:
    accepter: tcp,54321
    connector: serialdev,/dev/ttyUSB0,9600n81,local
    options:
        kickolduser: true
```
3. **Start service**: `sudo systemctl enable ser2net && sudo systemctl start ser2net`

### Mac Development Commands

#### TCP Mode (for Mac development)
```bash
# Connect directly to Pi's serial port over network
python3 evl-emu.py --debug --console --tcp-host rpi.local --tcp-port 54321

# With specific IP
python3 evl-emu.py --debug --console --tcp-host 192.168.1.100 --tcp-port 54321
```

#### Serial Mode (for Pi deployment)  
```bash
# Run directly on Pi with local serial connection
python3 evl-emu.py --debug --console
```

#### Testing Panel Communication
```bash
# Test DSC panel communication with detailed protocol analysis
python3 test_panel.py rpi.local

# Show IT-100 protocol information
python3 test_panel.py --info
```

### Dependencies
The project requires the `pyserial` module:
```bash
pip install pyserial
```

## Architecture

### Connection Abstraction Layer
The emulator uses a clean abstraction to support both serial and TCP connections:

1. **ConnectionInterface** (`evl-emu.py:182-204`)
   - Abstract base class defining connection interface
   - Supports both serial ports and TCP sockets uniformly

2. **Connection Types**:
   - **SerialConnection**: Direct serial port communication (for Pi deployment)
   - **TCPConnection**: Network-based communication (for Mac development)
   - **ConnectionFactory**: Creates appropriate connection type based on parameters

3. **Serial Interface** (Updated for abstraction)
   - `serialRead()`: Reads messages from DSC panel via connection abstraction
   - `serialWrite()`: Sends commands to DSC panel via connection abstraction
   - Supports both local serial and remote TCP connections

4. **Network Interface** (`evl-emu.py:336-423`)
   - `networkRead()`: Reads commands from Home Assistant client
   - `networkWrite()`: Sends responses to Home Assistant client
   - Listens on `0.0.0.0:4025` by default

5. **Message Handlers** 
   - `msghandler_dsc()`: Processes messages from DSC panel, updates zone states, relays to client
   - `msghandler_evl()`: Processes Envisalink commands from client, handles authentication and special commands

6. **Zone Management** 
   - `dsc_zone` class: Tracks individual zone state (open/closed) and timers
   - Supports 64 zones by default
   - Zone timers implement EVL-4 compatible countdown logic

### Process Architecture

The application uses Python multiprocessing with separate processes for:
- Serial port reading/writing
- Network connection handling
- DSC message processing
- EVL client message processing

Each client connection creates new network and message handler processes while terminating existing ones (single client support).

### Protocol Translation

The emulator translates between:
- **DSC IT-100 Protocol**: Serial communication with alarm panel
- **Envisalink Protocol**: Network communication with Home Assistant

Key protocol mappings:
- DSC commands (000-999) are passed through or translated
- EVL-specific commands (005, 008, 071) are handled locally
- Zone timer requests return formatted countdown values
- Virtual keypad sequences are converted to individual key presses

### Configuration Constants

Key settings in `evl-emu.py:27-42`:
- `SERIAL_PORT`: Default `/tmp/virtualserial` (changed from `/dev/it100`)
- `SERIAL_BAUD`: Default 9600
- `NETWORK_HOST/PORT`: Default `0.0.0.0:4025`
- `PC5401`: Enable compatibility mode for older panels
- `REMAP_STAY_TO_ZEROENTRY`: Convert stay arm to zero entry delay
- `CODE_LENGTH`: Expected code length (4 or 6 digits)

## IT-100 Protocol Library

### Complete Protocol Implementation (`it100_protocol.py`)
- **103 Commands**: All IT-100 commands with descriptions and categories
- **Smart Encoding/Decoding**: Automatic checksum calculation and validation
- **Helper Functions**: Easy command creation and response parsing
- **Data Interpretation**: Human-readable descriptions of all commands

### Key Functions
```python
from it100_protocol import *

# Create commands
poll = create_poll_command()
arm = create_arm_away_command(1)
disarm = create_disarm_command(1, "1234")

# Decode responses  
cmd, data, valid = IT100Protocol.decode_message(response)
description = IT100Protocol.describe_command(cmd, data)
```

### Testing Tools
- **`test_panel.py`**: Comprehensive DSC panel testing with protocol analysis
- **Protocol Information**: `python3 test_panel.py --info` shows all commands
- **Real-time Analysis**: Detailed breakdown of all panel responses

## Known Issues & Fixes

### Multiprocessing Connection Sharing
- **Issue**: TCP connections cannot be shared between processes on macOS
- **Solution**: Each process creates its own connection using connection parameters
- **Status**: Partially resolved (single connection architecture needed for ser2net)

### ser2net Limitations
- **Limitation**: Only allows one concurrent connection
- **Impact**: Multiple processes trying to connect causes connection drops
- **Workaround**: Use shared socket or single process architecture

## Development Notes

- The application logs to `~/evl-emu.log` by default
- Use `--console` flag to also output to stdout  
- Message checksums are validated on both serial and network interfaces
- Non-ASCII characters in serial input are filtered out to prevent protocol corruption
- Zone state changes are tracked in real-time and affect timer calculations
- Client authentication is handled automatically (accepts any credentials)

## Verified Hardware Setup

### Confirmed Working Configuration
- **Panel**: DSC IT-100 (firmware 1.03.02) connected to Raspberry Pi
- **64 Zones**: All detected and reporting real-time status
- **Connection**: ser2net on Pi → TCP → Mac development environment
- **Protocol**: Full IT-100 command set working with checksum validation