# IT-100 Data Interface Module Protocol Reference

## Overview

The IT-100 module is an API that allows third-party applications to communicate with PowerSeries™ security systems using hexadecimal ASCII codes over RS-232.

## Communication Protocol

### RS-232 Configuration
- **Default Baud Rate**: 9600 (8 data bits, no parity, 1 stop bit)
- **Connection**: Uses only RX, TX, and GND lines
- **Flow Control**: None (hardware/software flow control not supported)
- **Connector**: DB9

### Supported Baud Rates
| Baud Rate | Cable Length* |
|-----------|---------------|
| 9600 (default) | 98' (30.4m) |
| 19200 | 50' (15.2m) |
| 38400 | 25' (7.6m) |
| 57600 | 20' (6.0m) |
| 115200 | 8' (2.4m) |

*Cable Capacitance 50pF/ft

### Command Protocol Structure

```
CCC DDD...DDD CKS CR/LF
```

- **CCC**: 3-digit command (hex ASCII)
- **DDD...DDD**: Data bytes (variable length)
- **CKS**: Checksum (2 hex ASCII characters)
- **CR/LF**: Carriage return (0Dh) + Line feed (0Ah)

### Checksum Calculation
1. Add hex values of all command and data digits
2. Truncate result to 8 bits
3. Convert upper and lower nibbles to ASCII characters

**Example**: Command 654 with data 3
- ASCII: 36 35 34 33
- Checksum: 36 + 35 + 34 + 33 = D2

### Handshaking
- Only Application Originated Commands initiate handshaking
- IT-100 responds with Command Acknowledge (500) or Command Error (501)
- IT-100 cannot determine if application is active/inactive

## Command Ranges

- **Application Originated**: 000-499
- **IT-100 Originated**: 500-999

## Application Originated Commands (000-499)

### System Commands

| Command | Data | Description |
|---------|------|-------------|
| 000 | 0 | Poll - Verifies communication |
| 001 | 0 | Status Request - Get system status |
| 002 | 0 | Labels Request - Get all labels |

### Time and Date

| Command | Data | Description |
|---------|------|-------------|
| 010 | 10 (hhmmMMDDYY) | Set Time and Date |

### Control Commands

| Command | Data | Description |
|---------|------|-------------|
| 020 | 2 (Partition 1-8, Program 1-4) | Command Output Control |
| 030 | 1 (Partition 1-8) | Partition Arm - Away |
| 031 | 1 (Partition 1-8) | Partition Arm - Stay |
| 032 | 1 (Partition 1-8) | Partition Arm - No Entry Delay |
| 033 | 7 (Partition + 6-digit code) | Partition Arm - With Code |
| 040 | 7 (Partition + 6-digit code) | Partition Disarm - With Code |

### Configuration Commands

| Command | Data | Description |
|---------|------|-------------|
| 055 | 1 (1=On, 0=Off) | Time Stamp Control |
| 056 | 1 (1=On, 0=Off) | Time/Date Broadcast Control |
| 057 | 1 (1=On, 0=Off) | Temperature Broadcast Control |
| 058 | 1 (1=On, 0=Off) | Virtual Keypad Control |

### Emergency and Keypad Commands

| Command | Data | Description |
|---------|------|-------------|
| 060 | 1 (1=Fire, 2=Ambulance, 3=Panic) | Trigger Panic Alarm |
| 070 | 1 (Key code) | Key Pressed (Virtual Keypad) |

### System Configuration

| Command | Data | Description |
|---------|------|-------------|
| 080 | 1 (0-4 for baud rates) | Baud Rate Change |

### Temperature Control (Escort Module)

| Command | Data | Description |
|---------|------|-------------|
| 095 | 1 (Thermostat 1-4) | Get Temperature Set Point |
| 096 | 8 (T,S,M,A1,A2,A3) | Temperature Change |
| 097 | 1 (Thermostat 1-4) | Save Temperature Setting |

### Access Code

| Command | Data | Description |
|---------|------|-------------|
| 200 | 6 (6-digit access code) | Code Send |

## IT-100 Originated Commands (500-999)

### System Response Commands

| Command | Data | Description |
|---------|------|-------------|
| 500 | 3 (CMD received) | Command Acknowledge |
| 501 | 0 | Command Error (bad checksum) |
| 502 | 3 (Error code) | System Error |

### Broadcast Commands

| Command | Data | Description |
|---------|------|-------------|
| 550 | 10 (hhmmMMDDYY) | Time/Date Broadcast |
| 560 | 10 (hhmmMMDDYY) | Ring Detected |
| 561 | 4 (TT, T1-T3) | Indoor Temperature Broadcast |
| 562 | 4 (TT, T1-T3) | Outdoor Temperature Broadcast |
| 563 | 8 (TT, C1-C3, H1-H3) | Thermostat Set Points |
| 570 | 35 (Label# + 32 chars) | Broadcast Labels |
| 580 | 1 (Baud rate value) | Baud Rate Set |

### Zone Status Commands

| Command | Data | Description |
|---------|------|-------------|
| 601 | 4 (Partition, Zone) | Zone Alarm |
| 602 | 4 (Partition, Zone) | Zone Alarm Restore |
| 603 | 4 (Partition, Zone) | Zone Tamper |
| 604 | 4 (Partition, Zone) | Zone Tamper Restore |
| 605 | 3 (Zone) | Zone Fault |
| 606 | 3 (Zone) | Zone Fault Restore |
| 609 | 3 (Zone) | Zone Open |
| 610 | 3 (Zone) | Zone Restored |

### Emergency Key Commands

| Command | Data | Description |
|---------|------|-------------|
| 620 | 4 (0000) | Duress Alarm |
| 621 | 0 | [F] Key Alarm |
| 622 | 0 | [F] Key Restoral |
| 623 | 0 | [A] Key Alarm |
| 624 | 0 | [A] Key Restoral |
| 625 | 0 | [P] Key Alarm |
| 626 | 0 | [P] Key Restoral |

### Auxiliary Input Commands

| Command | Data | Description |
|---------|------|-------------|
| 631 | 0 | Auxiliary Input Alarm |
| 632 | 0 | Auxiliary Input Alarm Restored |

### Partition Status Commands

| Command | Data | Description |
|---------|------|-------------|
| 650 | 1 (Partition) | Partition Ready |
| 651 | 1 (Partition) | Partition Not Ready |
| 652 | 2 (Partition, Mode) | Partition Armed - Descriptive Mode |
| 653 | 1 (Partition) | Partition Ready to Force Arm |
| 654 | 1 (Partition) | Partition In Alarm |
| 655 | 1 (Partition) | Partition Disarmed |
| 656 | 1 (Partition) | Exit Delay in Progress |
| 657 | 1 (Partition) | Entry Delay in Progress |
| 658 | 1 (Partition) | Keypad Lock-out |
| 659 | 1 (Partition) | Keypad Blanking |
| 660 | 1 (Partition) | Command Output In Progress |
| 670 | 1 (Partition) | Invalid Access Code |
| 671 | 1 (Partition) | Function Not Available |
| 672 | 1 (Partition) | Fail to Arm |
| 673 | 1 (Partition) | Partition Busy |

### User Activity Commands

| Command | Data | Description |
|---------|------|-------------|
| 700 | 5 (Partition, User Code) | User Closing |
| 701 | 1 (Partition) | Special Closing |
| 702 | 1 (Partition) | Partial Closing |
| 750 | 5 (Partition, User Code) | User Opening |
| 751 | 1 (Partition) | Special Opening |

### Trouble Commands

| Command | Data | Description |
|---------|------|-------------|
| 800 | 0 | Panel Battery Trouble |
| 801 | 0 | Panel Battery Trouble Restore |
| 802 | 0 | Panel AC Trouble |
| 803 | 0 | Panel AC Restore |
| 806 | 0 | System Bell Trouble |
| 807 | 0 | System Bell Trouble Restoral |
| 810 | 0 | TLM Line 1 Trouble |
| 811 | 0 | TLM Line 1 Trouble Restored |
| 812 | 0 | TLM Line 2 Trouble |
| 813 | 0 | TLM Line 2 Trouble Restored |
| 814 | 0 | FTC Trouble |
| 816 | 0 | Buffer Near Full |
| 821 | 3 (Zone) | General Device Low Battery |
| 822 | 3 (Zone) | General Device Low Battery Restore |
| 825 | 3 (Key 001-016) | Wireless Key Low Battery Trouble |
| 826 | 3 (Key 001-016) | Wireless Key Low Battery Restore |
| 827 | 3 (Keypad 001-004) | Handheld Keypad Low Battery |
| 828 | 3 (Keypad 001-004) | Handheld Keypad Low Battery Restore |
| 829 | 0 | General System Tamper |
| 830 | 0 | General System Tamper Restore |
| 831 | 0 | Home Automation Trouble |
| 832 | 0 | Home Automation Trouble Restore |
| 840 | 1 (Partition) | Trouble Status (LED ON) |
| 841 | 1 (Partition) | Trouble Status Restore (LED OFF) |
| 842 | 0 | Fire Trouble Alarm |
| 843 | 0 | Fire Trouble Alarm Restored |

### Virtual Keypad Commands

| Command | Data | Description |
|---------|------|-------------|
| 900 | 2 (Partition, Code length) | Code Required |
| 901 | 6-37 (Line, Column, Chars, Data) | LCD Update |
| 902 | 4 (Type, Line, Column) | LCD Cursor |
| 903 | 2 (LED#, Status) | LED Status |
| 904 | 3 (Beep duration 0-255) | Beep Status |
| 905 | 4 (Control, Beeps, Interval) | Tone Status |
| 906 | 3 (Buzzer duration 0-255) | Buzzer Status |
| 907 | 0 | Door Chime Status |
| 908 | 6 (Version info) | Software Version |

## Key Codes for Virtual Keypad (Command 070)

### Numeric Keys
- **0-9**: 30h-39h
- **\***: 2Ah
- **#**: 23h

### Emergency Keys
- **F** (Fire): 46h
- **A** (Ambulance): 41h
- **P** (Panic): 50h

### Function Keys
- **Function 1-5**: 61h-65h (a-e)

### Navigation Keys
- **Left Arrow**: 3Ch (<)
- **Right Arrow**: 3Eh (>)
- **Both Arrows**: 3Dh (=)
- **Break Key**: 5Eh (^)

## Error Codes

| Code | Description |
|------|-------------|
| 017 | Keybus Busy - Installer Mode |
| 021 | Requested Partition is out of Range |
| 023 | Partition is not Armed |
| 024 | Partition is not Ready to Arm |
| 026 | User Code Not Required |
| 028 | Virtual Keypad is Disabled |
| 029 | Not Valid Parameter |
| 030 | Keypad Does Not Come Out of Blank Mode |
| 031 | IT-100 is already in Thermostat Menu |
| 032 | IT-100 is NOT in Thermostat Menu |
| 033 | No response from thermostat or Escort™ module |

## Armed Mode Values (Command 652)

| Mode | Description |
|------|-------------|
| 0 | Away |
| 1 | Stay |
| 2 | Away, No Delay |
| 3 | Stay, No Delay |

## LED Status Values (Command 903)

### LED Numbers
1. Ready
2. Armed
3. Memory
4. Bypass
5. Trouble
6. Program
7. Fire
8. Backlight
9. AC

### LED Status
- **0**: OFF
- **1**: ON
- **2**: Flashing

## Important Notes

### Response Detection and Timing

**Multi-part Response Handling:**
- Commands 001 (Status Request) and 002 (Labels Request) generate multiple responses
- No end-of-transmission indicator exists in the protocol
- Implement timeout-based detection (recommended: 500-1000ms after last response)
- Status Request can generate 1-90+ responses depending on system configuration

**Status Request (001) Response Sequence:**
1. Software Version (908) - always first
2. Partition Status commands - variable count (0-8)
3. Trouble LED commands - variable count (0-8) 
4. LED Status commands - exactly 9 (reliable endpoint indicator)
5. Zone Status commands - variable count (0-64)

**Labels Request (002) Response:**
- Multiple Broadcast Labels (570) commands
- Covers zones (001-064), alarms (065-067), partitions (101-108), command outputs (120-151)
- Use timeout detection for completion

### Code Format
- All codes must be 6 digits
- For 4-digit codes, append "00" (e.g., "1234" becomes "123400")

### Virtual Keypad
- Must be enabled (Command 058) for keypad functions to work
- Default setting is enabled

### Temperature Values
- 3-digit decimal representation of signed byte (-127 to +127°F or °C)
- Most significant bit is sign bit

### Long Keypresses
- For operations requiring >1.5 seconds, send keypress + 1.5s delay + break key (070^F5)

### Timing Considerations
- Programming delays vary dramatically based on system configuration
- No buffering - events during application downtime are lost
- Wait for acknowledgment before sending next command

### Power-up Behavior
- First command after power-up may show incorrect partition info
- IT-100 reports default states until it detects state transitions
- Configuration commands stored in EEPROM survive power loss

## Example Command Sequences

### Bypass a Zone
1. Enable Virtual Keypad: `0581`
2. Enter bypass menu: `070*` + `070^` + `0701` + `070^`
3. Enter access code if required: `200xxxxxx`
4. Enter zone number: `070x` + `070^` + `070x` + `070^`
5. Exit menu: `070#` + `070^`

### Arm Partition with Code
```
033 1 123400 [checksum] CR LF
```

### Set Temperature
1. Get current settings: `0951`
2. Change cool setpoint: `0961C=025`
3. Change heat setpoint: `0961h=015`
4. Save settings: `0971`