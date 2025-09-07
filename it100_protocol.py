#!/usr/bin/env python3
"""
IT-100 Data Interface Module Protocol Library

This module provides a complete implementation of the IT-100 protocol with:
- All command codes and descriptions
- Helper functions for encoding/decoding messages
- Command validation and parsing
- Human-readable descriptions and data interpretation
"""

from enum import Enum
from typing import Dict, Optional, Tuple, Union
from dataclasses import dataclass
import re

# =============================================================================
# Command Categories and Definitions
# =============================================================================

class CommandCategory(Enum):
    """Command categories for organization"""
    SYSTEM = "System Commands"
    TIME_DATE = "Time and Date"
    CONTROL = "Control Commands"
    CONFIG = "Configuration Commands"
    EMERGENCY = "Emergency and Keypad Commands"
    TEMPERATURE = "Temperature Control"
    ACCESS = "Access Code"
    RESPONSE = "System Response Commands"
    BROADCAST = "Broadcast Commands"
    ZONE_STATUS = "Zone Status Commands"
    EMERGENCY_KEY = "Emergency Key Commands"
    AUX_INPUT = "Auxiliary Input Commands"
    PARTITION_STATUS = "Partition Status Commands"
    USER_ACTIVITY = "User Activity Commands"
    TROUBLE = "Trouble Commands"
    VIRTUAL_KEYPAD = "Virtual Keypad Commands"

@dataclass
class CommandInfo:
    """Information about a specific command"""
    code: str
    name: str
    description: str
    category: CommandCategory
    data_length: int
    data_description: str
    direction: str  # "to_panel" or "from_panel"
    
class Commands:
    """IT-100 command definitions and utilities"""
    
    # Application Originated Commands (000-499)
    TO_PANEL = {
        # System Commands
        "000": CommandInfo("000", "Poll", "Verifies communication", 
                          CommandCategory.SYSTEM, 0, "None", "to_panel"),
        "001": CommandInfo("001", "Status Request", "Get system status", 
                          CommandCategory.SYSTEM, 0, "None", "to_panel"),
        "002": CommandInfo("002", "Labels Request", "Get all labels", 
                          CommandCategory.SYSTEM, 0, "None", "to_panel"),
        
        # Time and Date
        "010": CommandInfo("010", "Set Time and Date", "Set system time and date", 
                          CommandCategory.TIME_DATE, 10, "hhmmMMDDYY", "to_panel"),
        
        # Control Commands
        "020": CommandInfo("020", "Command Output Control", "Control programmable outputs", 
                          CommandCategory.CONTROL, 2, "Partition 1-8, Program 1-4", "to_panel"),
        "030": CommandInfo("030", "Partition Arm - Away", "Arm partition in away mode", 
                          CommandCategory.CONTROL, 1, "Partition 1-8", "to_panel"),
        "031": CommandInfo("031", "Partition Arm - Stay", "Arm partition in stay mode", 
                          CommandCategory.CONTROL, 1, "Partition 1-8", "to_panel"),
        "032": CommandInfo("032", "Partition Arm - No Entry Delay", "Arm partition with no entry delay", 
                          CommandCategory.CONTROL, 1, "Partition 1-8", "to_panel"),
        "033": CommandInfo("033", "Partition Arm - With Code", "Arm partition using access code", 
                          CommandCategory.CONTROL, 7, "Partition + 6-digit code", "to_panel"),
        "040": CommandInfo("040", "Partition Disarm", "Disarm partition using access code", 
                          CommandCategory.CONTROL, 7, "Partition + 6-digit code", "to_panel"),
        
        # Configuration Commands
        "055": CommandInfo("055", "Time Stamp Control", "Enable/disable timestamps", 
                          CommandCategory.CONFIG, 1, "1=On, 0=Off", "to_panel"),
        "056": CommandInfo("056", "Time/Date Broadcast Control", "Enable/disable time/date broadcasts", 
                          CommandCategory.CONFIG, 1, "1=On, 0=Off", "to_panel"),
        "057": CommandInfo("057", "Temperature Broadcast Control", "Enable/disable temperature broadcasts", 
                          CommandCategory.CONFIG, 1, "1=On, 0=Off", "to_panel"),
        "058": CommandInfo("058", "Virtual Keypad Control", "Enable/disable virtual keypad", 
                          CommandCategory.CONFIG, 1, "1=On, 0=Off", "to_panel"),
        
        # Emergency and Keypad Commands
        "060": CommandInfo("060", "Trigger Panic Alarm", "Trigger emergency panic alarm", 
                          CommandCategory.EMERGENCY, 1, "1=Fire, 2=Ambulance, 3=Panic", "to_panel"),
        "070": CommandInfo("070", "Key Pressed", "Virtual keypad key press", 
                          CommandCategory.EMERGENCY, 1, "Key code", "to_panel"),
        
        # System Configuration
        "080": CommandInfo("080", "Baud Rate Change", "Change communication baud rate", 
                          CommandCategory.CONFIG, 1, "0-4 for baud rates", "to_panel"),
        
        # Temperature Control (Escort Module)
        "095": CommandInfo("095", "Get Temperature Set Point", "Get thermostat set point", 
                          CommandCategory.TEMPERATURE, 1, "Thermostat 1-4", "to_panel"),
        "096": CommandInfo("096", "Temperature Change", "Change temperature setting", 
                          CommandCategory.TEMPERATURE, 8, "T,S,M,A1,A2,A3", "to_panel"),
        "097": CommandInfo("097", "Save Temperature Setting", "Save thermostat setting to memory", 
                          CommandCategory.TEMPERATURE, 1, "Thermostat 1-4", "to_panel"),
        
        # Access Code
        "200": CommandInfo("200", "Code Send", "Send 6-digit access code", 
                          CommandCategory.ACCESS, 6, "6-digit access code", "to_panel"),
    }
    
    # IT-100 Originated Commands (500-999)
    FROM_PANEL = {
        # System Response Commands
        "500": CommandInfo("500", "Command Acknowledge", "Acknowledge received command", 
                          CommandCategory.RESPONSE, 3, "CMD received", "from_panel"),
        "501": CommandInfo("501", "Command Error", "Command error (bad checksum)", 
                          CommandCategory.RESPONSE, 0, "None", "from_panel"),
        "502": CommandInfo("502", "System Error", "System error code", 
                          CommandCategory.RESPONSE, 3, "Error code", "from_panel"),
        
        # Broadcast Commands
        "550": CommandInfo("550", "Time/Date Broadcast", "Current system time/date", 
                          CommandCategory.BROADCAST, 10, "hhmmMMDDYY", "from_panel"),
        "560": CommandInfo("560", "Ring Detected", "Phone ring detected", 
                          CommandCategory.BROADCAST, 10, "hhmmMMDDYY", "from_panel"),
        "561": CommandInfo("561", "Indoor Temperature Broadcast", "Indoor temperature reading", 
                          CommandCategory.BROADCAST, 4, "TT, T1-T3", "from_panel"),
        "562": CommandInfo("562", "Outdoor Temperature Broadcast", "Outdoor temperature reading", 
                          CommandCategory.BROADCAST, 4, "TT, T1-T3", "from_panel"),
        "563": CommandInfo("563", "Thermostat Set Points", "Current thermostat settings", 
                          CommandCategory.BROADCAST, 8, "TT, C1-C3, H1-H3", "from_panel"),
        "570": CommandInfo("570", "Broadcast Labels", "Zone/partition labels", 
                          CommandCategory.BROADCAST, 35, "Label# + 32 chars", "from_panel"),
        "580": CommandInfo("580", "Baud Rate Set", "Baud rate change confirmation", 
                          CommandCategory.BROADCAST, 1, "Baud rate value", "from_panel"),
        
        # Zone Status Commands
        "601": CommandInfo("601", "Zone Alarm", "Zone in alarm state", 
                          CommandCategory.ZONE_STATUS, 4, "Partition, Zone", "from_panel"),
        "602": CommandInfo("602", "Zone Alarm Restore", "Zone alarm restored", 
                          CommandCategory.ZONE_STATUS, 4, "Partition, Zone", "from_panel"),
        "603": CommandInfo("603", "Zone Tamper", "Zone tamper detected", 
                          CommandCategory.ZONE_STATUS, 4, "Partition, Zone", "from_panel"),
        "604": CommandInfo("604", "Zone Tamper Restore", "Zone tamper restored", 
                          CommandCategory.ZONE_STATUS, 4, "Partition, Zone", "from_panel"),
        "605": CommandInfo("605", "Zone Fault", "Zone fault detected", 
                          CommandCategory.ZONE_STATUS, 3, "Zone", "from_panel"),
        "606": CommandInfo("606", "Zone Fault Restore", "Zone fault restored", 
                          CommandCategory.ZONE_STATUS, 3, "Zone", "from_panel"),
        "609": CommandInfo("609", "Zone Open", "Zone opened", 
                          CommandCategory.ZONE_STATUS, 3, "Zone", "from_panel"),
        "610": CommandInfo("610", "Zone Restored", "Zone closed/restored", 
                          CommandCategory.ZONE_STATUS, 3, "Zone", "from_panel"),
        
        # Emergency Key Commands
        "620": CommandInfo("620", "Duress Alarm", "Duress code entered", 
                          CommandCategory.EMERGENCY_KEY, 4, "0000", "from_panel"),
        "621": CommandInfo("621", "[F] Key Alarm", "Fire key pressed", 
                          CommandCategory.EMERGENCY_KEY, 0, "None", "from_panel"),
        "622": CommandInfo("622", "[F] Key Restoral", "Fire key alarm cleared", 
                          CommandCategory.EMERGENCY_KEY, 0, "None", "from_panel"),
        "623": CommandInfo("623", "[A] Key Alarm", "Auxiliary key pressed", 
                          CommandCategory.EMERGENCY_KEY, 0, "None", "from_panel"),
        "624": CommandInfo("624", "[A] Key Restoral", "Auxiliary key alarm cleared", 
                          CommandCategory.EMERGENCY_KEY, 0, "None", "from_panel"),
        "625": CommandInfo("625", "[P] Key Alarm", "Panic key pressed", 
                          CommandCategory.EMERGENCY_KEY, 0, "None", "from_panel"),
        "626": CommandInfo("626", "[P] Key Restoral", "Panic key alarm cleared", 
                          CommandCategory.EMERGENCY_KEY, 0, "None", "from_panel"),
        
        # Auxiliary Input Commands
        "631": CommandInfo("631", "Auxiliary Input Alarm", "Auxiliary input activated", 
                          CommandCategory.AUX_INPUT, 0, "None", "from_panel"),
        "632": CommandInfo("632", "Auxiliary Input Alarm Restored", "Auxiliary input restored", 
                          CommandCategory.AUX_INPUT, 0, "None", "from_panel"),
        
        # Partition Status Commands
        "650": CommandInfo("650", "Partition Ready", "Partition ready to arm", 
                          CommandCategory.PARTITION_STATUS, 1, "Partition", "from_panel"),
        "651": CommandInfo("651", "Partition Not Ready", "Partition not ready to arm", 
                          CommandCategory.PARTITION_STATUS, 1, "Partition", "from_panel"),
        "652": CommandInfo("652", "Partition Armed", "Partition armed with mode", 
                          CommandCategory.PARTITION_STATUS, 2, "Partition, Mode", "from_panel"),
        "653": CommandInfo("653", "Partition Ready to Force Arm", "Partition ready for force arm", 
                          CommandCategory.PARTITION_STATUS, 1, "Partition", "from_panel"),
        "654": CommandInfo("654", "Partition In Alarm", "Partition in alarm state", 
                          CommandCategory.PARTITION_STATUS, 1, "Partition", "from_panel"),
        "655": CommandInfo("655", "Partition Disarmed", "Partition disarmed", 
                          CommandCategory.PARTITION_STATUS, 1, "Partition", "from_panel"),
        "656": CommandInfo("656", "Exit Delay in Progress", "Exit delay countdown active", 
                          CommandCategory.PARTITION_STATUS, 1, "Partition", "from_panel"),
        "657": CommandInfo("657", "Entry Delay in Progress", "Entry delay countdown active", 
                          CommandCategory.PARTITION_STATUS, 1, "Partition", "from_panel"),
        "658": CommandInfo("658", "Keypad Lock-out", "Keypad locked due to invalid codes", 
                          CommandCategory.PARTITION_STATUS, 1, "Partition", "from_panel"),
        "659": CommandInfo("659", "Keypad Blanking", "Keypad display blanked", 
                          CommandCategory.PARTITION_STATUS, 1, "Partition", "from_panel"),
        "660": CommandInfo("660", "Command Output In Progress", "Output command executing", 
                          CommandCategory.PARTITION_STATUS, 1, "Partition", "from_panel"),
        "670": CommandInfo("670", "Invalid Access Code", "Invalid code entered", 
                          CommandCategory.PARTITION_STATUS, 1, "Partition", "from_panel"),
        "671": CommandInfo("671", "Function Not Available", "Requested function not available", 
                          CommandCategory.PARTITION_STATUS, 1, "Partition", "from_panel"),
        "672": CommandInfo("672", "Fail to Arm", "Partition failed to arm", 
                          CommandCategory.PARTITION_STATUS, 1, "Partition", "from_panel"),
        "673": CommandInfo("673", "Partition Busy", "Partition busy, try again", 
                          CommandCategory.PARTITION_STATUS, 1, "Partition", "from_panel"),
        
        # User Activity Commands
        "700": CommandInfo("700", "User Closing", "Partition armed by user", 
                          CommandCategory.USER_ACTIVITY, 5, "Partition, User Code", "from_panel"),
        "701": CommandInfo("701", "Special Closing", "Special arming event", 
                          CommandCategory.USER_ACTIVITY, 1, "Partition", "from_panel"),
        "702": CommandInfo("702", "Partial Closing", "Partial arming event", 
                          CommandCategory.USER_ACTIVITY, 1, "Partition", "from_panel"),
        "750": CommandInfo("750", "User Opening", "Partition disarmed by user", 
                          CommandCategory.USER_ACTIVITY, 5, "Partition, User Code", "from_panel"),
        "751": CommandInfo("751", "Special Opening", "Special disarming event", 
                          CommandCategory.USER_ACTIVITY, 1, "Partition", "from_panel"),
        
        # Trouble Commands  
        "800": CommandInfo("800", "Panel Battery Trouble", "Main panel battery low", 
                          CommandCategory.TROUBLE, 0, "None", "from_panel"),
        "801": CommandInfo("801", "Panel Battery Trouble Restore", "Main panel battery restored", 
                          CommandCategory.TROUBLE, 0, "None", "from_panel"),
        "802": CommandInfo("802", "Panel AC Trouble", "Main panel AC power lost", 
                          CommandCategory.TROUBLE, 0, "None", "from_panel"),
        "803": CommandInfo("803", "Panel AC Restore", "Main panel AC power restored", 
                          CommandCategory.TROUBLE, 0, "None", "from_panel"),
        "806": CommandInfo("806", "System Bell Trouble", "Bell circuit trouble", 
                          CommandCategory.TROUBLE, 0, "None", "from_panel"),
        "807": CommandInfo("807", "System Bell Trouble Restoral", "Bell circuit restored", 
                          CommandCategory.TROUBLE, 0, "None", "from_panel"),
        "810": CommandInfo("810", "TLM Line 1 Trouble", "Phone line 1 trouble", 
                          CommandCategory.TROUBLE, 0, "None", "from_panel"),
        "811": CommandInfo("811", "TLM Line 1 Trouble Restored", "Phone line 1 restored", 
                          CommandCategory.TROUBLE, 0, "None", "from_panel"),
        "812": CommandInfo("812", "TLM Line 2 Trouble", "Phone line 2 trouble", 
                          CommandCategory.TROUBLE, 0, "None", "from_panel"),
        "813": CommandInfo("813", "TLM Line 2 Trouble Restored", "Phone line 2 restored", 
                          CommandCategory.TROUBLE, 0, "None", "from_panel"),
        "814": CommandInfo("814", "FTC Trouble", "Failure to communicate", 
                          CommandCategory.TROUBLE, 0, "None", "from_panel"),
        "816": CommandInfo("816", "Buffer Near Full", "Event buffer nearly full", 
                          CommandCategory.TROUBLE, 0, "None", "from_panel"),
        "821": CommandInfo("821", "General Device Low Battery", "Device battery low", 
                          CommandCategory.TROUBLE, 3, "Zone", "from_panel"),
        "822": CommandInfo("822", "General Device Low Battery Restore", "Device battery restored", 
                          CommandCategory.TROUBLE, 3, "Zone", "from_panel"),
        "825": CommandInfo("825", "Wireless Key Low Battery Trouble", "Wireless key battery low", 
                          CommandCategory.TROUBLE, 3, "Key 001-016", "from_panel"),
        "826": CommandInfo("826", "Wireless Key Low Battery Restore", "Wireless key battery restored", 
                          CommandCategory.TROUBLE, 3, "Key 001-016", "from_panel"),
        "827": CommandInfo("827", "Handheld Keypad Low Battery", "Keypad battery low", 
                          CommandCategory.TROUBLE, 3, "Keypad 001-004", "from_panel"),
        "828": CommandInfo("828", "Handheld Keypad Low Battery Restore", "Keypad battery restored", 
                          CommandCategory.TROUBLE, 3, "Keypad 001-004", "from_panel"),
        "829": CommandInfo("829", "General System Tamper", "System tamper detected", 
                          CommandCategory.TROUBLE, 0, "None", "from_panel"),
        "830": CommandInfo("830", "General System Tamper Restore", "System tamper restored", 
                          CommandCategory.TROUBLE, 0, "None", "from_panel"),
        "831": CommandInfo("831", "Home Automation Trouble", "Home automation system trouble", 
                          CommandCategory.TROUBLE, 0, "None", "from_panel"),
        "832": CommandInfo("832", "Home Automation Trouble Restore", "Home automation restored", 
                          CommandCategory.TROUBLE, 0, "None", "from_panel"),
        "840": CommandInfo("840", "Trouble Status", "Trouble LED on", 
                          CommandCategory.TROUBLE, 1, "Partition", "from_panel"),
        "841": CommandInfo("841", "Trouble Status Restore", "Trouble LED off", 
                          CommandCategory.TROUBLE, 1, "Partition", "from_panel"),
        "842": CommandInfo("842", "Fire Trouble Alarm", "Fire system trouble", 
                          CommandCategory.TROUBLE, 0, "None", "from_panel"),
        "843": CommandInfo("843", "Fire Trouble Alarm Restored", "Fire system trouble cleared", 
                          CommandCategory.TROUBLE, 0, "None", "from_panel"),
        
        # Virtual Keypad Commands
        "900": CommandInfo("900", "Code Required", "System requesting access code", 
                          CommandCategory.VIRTUAL_KEYPAD, 2, "Partition, Code length", "from_panel"),
        "901": CommandInfo("901", "LCD Update", "LCD display content update", 
                          CommandCategory.VIRTUAL_KEYPAD, 37, "Line, Column, Chars, Data", "from_panel"),
        "902": CommandInfo("902", "LCD Cursor", "LCD cursor position", 
                          CommandCategory.VIRTUAL_KEYPAD, 4, "Type, Line, Column", "from_panel"),
        "903": CommandInfo("903", "LED Status", "LED indicator status", 
                          CommandCategory.VIRTUAL_KEYPAD, 2, "LED#, Status", "from_panel"),
        "904": CommandInfo("904", "Beep Status", "Keypad beep command", 
                          CommandCategory.VIRTUAL_KEYPAD, 3, "Beep duration 0-255", "from_panel"),
        "905": CommandInfo("905", "Tone Status", "Keypad tone command", 
                          CommandCategory.VIRTUAL_KEYPAD, 4, "Control, Beeps, Interval", "from_panel"),
        "906": CommandInfo("906", "Buzzer Status", "Keypad buzzer command", 
                          CommandCategory.VIRTUAL_KEYPAD, 3, "Buzzer duration 0-255", "from_panel"),
        "907": CommandInfo("907", "Door Chime Status", "Door chime activation", 
                          CommandCategory.VIRTUAL_KEYPAD, 0, "None", "from_panel"),
        "908": CommandInfo("908", "Software Version", "IT-100 firmware version", 
                          CommandCategory.VIRTUAL_KEYPAD, 6, "Version info", "from_panel"),
    }
    
    # Combined dictionary for lookups
    ALL_COMMANDS = {**TO_PANEL, **FROM_PANEL}

# =============================================================================
# Enums for Various Constants
# =============================================================================

class PanicType(Enum):
    """Panic alarm types for command 060"""
    FIRE = "1"
    AMBULANCE = "2" 
    PANIC = "3"

class ArmedMode(Enum):
    """Armed mode values for command 652"""
    AWAY = "0"
    STAY = "1"
    AWAY_NO_DELAY = "2"
    STAY_NO_DELAY = "3"

class LEDNumber(Enum):
    """LED indicator numbers for command 903"""
    READY = "1"
    ARMED = "2"
    MEMORY = "3"
    BYPASS = "4"
    TROUBLE = "5"
    PROGRAM = "6"
    FIRE = "7"
    BACKLIGHT = "8"
    AC = "9"

class LEDStatus(Enum):
    """LED status values for command 903"""
    OFF = "0"
    ON = "1"
    FLASHING = "2"

class KeyCode(Enum):
    """Virtual keypad key codes for command 070"""
    # Numeric keys
    KEY_0 = "30"  # 0x30
    KEY_1 = "31"  # 0x31
    KEY_2 = "32"  # 0x32
    KEY_3 = "33"  # 0x33
    KEY_4 = "34"  # 0x34
    KEY_5 = "35"  # 0x35
    KEY_6 = "36"  # 0x36
    KEY_7 = "37"  # 0x37
    KEY_8 = "38"  # 0x38
    KEY_9 = "39"  # 0x39
    KEY_STAR = "2A"  # *
    KEY_POUND = "23"  # #
    
    # Emergency keys
    KEY_FIRE = "46"  # F
    KEY_AMBULANCE = "41"  # A
    KEY_PANIC = "50"  # P
    
    # Function keys
    KEY_FUNC1 = "61"  # a
    KEY_FUNC2 = "62"  # b
    KEY_FUNC3 = "63"  # c
    KEY_FUNC4 = "64"  # d
    KEY_FUNC5 = "65"  # e
    
    # Navigation keys
    KEY_LEFT = "3C"  # <
    KEY_RIGHT = "3E"  # >
    KEY_BOTH = "3D"  # =
    KEY_BREAK = "5E"  # ^

class ErrorCode(Enum):
    """IT-100 error codes"""
    KEYBUS_BUSY = "017"
    PARTITION_OUT_OF_RANGE = "021"
    PARTITION_NOT_ARMED = "023"
    PARTITION_NOT_READY = "024"
    CODE_NOT_REQUIRED = "026"
    VIRTUAL_KEYPAD_DISABLED = "028"
    INVALID_PARAMETER = "029"
    KEYPAD_BLANK_MODE = "030"
    IN_THERMOSTAT_MENU = "031"
    NOT_IN_THERMOSTAT_MENU = "032"
    NO_THERMOSTAT_RESPONSE = "033"

# =============================================================================
# Protocol Helper Functions
# =============================================================================

class IT100Protocol:
    """IT-100 protocol encode/decode utilities"""
    
    @staticmethod
    def calculate_checksum(message: str) -> str:
        """
        Calculate IT-100 checksum for a message.
        
        Args:
            message: Command + data string (without checksum)
            
        Returns:
            Two-character hex checksum string
        """
        total = sum(ord(c) for c in message)
        checksum = total & 0xFF  # Truncate to 8 bits
        return f"{checksum:02X}"
    
    @staticmethod
    def encode_message(command: str, data: str = "") -> str:
        """
        Encode a complete IT-100 message with checksum and terminators.
        
        Args:
            command: 3-digit command code
            data: Optional data payload
            
        Returns:
            Complete message ready for transmission
        """
        if len(command) != 3:
            raise ValueError("Command must be exactly 3 digits")
            
        message_body = command + data
        checksum = IT100Protocol.calculate_checksum(message_body)
        return message_body + checksum + "\r\n"
    
    @staticmethod
    def decode_message(raw_message: str) -> Tuple[str, str, bool]:
        """
        Decode a received IT-100 message and verify checksum.
        
        Args:
            raw_message: Raw received message
            
        Returns:
            Tuple of (command, data, checksum_valid)
        """
        # Remove CR/LF terminators
        message = raw_message.strip()
        
        if len(message) < 5:  # Minimum: 3 cmd + 2 checksum
            return "", "", False
            
        # Extract components
        command = message[:3]
        received_checksum = message[-2:]
        data = message[3:-2]
        
        # Verify checksum
        expected_checksum = IT100Protocol.calculate_checksum(command + data)
        checksum_valid = received_checksum.upper() == expected_checksum.upper()
        
        return command, data, checksum_valid
    
    @staticmethod
    def get_command_info(command: str) -> Optional[CommandInfo]:
        """
        Get information about a specific command.
        
        Args:
            command: 3-digit command code
            
        Returns:
            CommandInfo object or None if not found
        """
        return Commands.ALL_COMMANDS.get(command)
    
    @staticmethod
    def is_application_command(command: str) -> bool:
        """Check if command is application-originated (000-499)"""
        try:
            code = int(command)
            return 0 <= code <= 499
        except (ValueError, TypeError):
            return False
    
    @staticmethod
    def is_panel_command(command: str) -> bool:
        """Check if command is panel-originated (500-999)"""
        try:
            code = int(command)
            return 500 <= code <= 999
        except (ValueError, TypeError):
            return False
    
    @staticmethod
    def format_access_code(code: str) -> str:
        """
        Format access code to 6 digits (pad 4-digit codes with '00').
        
        Args:
            code: 4 or 6 digit access code
            
        Returns:
            6-digit formatted code
        """
        if len(code) == 4:
            return code + "00"
        elif len(code) == 6:
            return code
        else:
            raise ValueError("Access code must be 4 or 6 digits")
    
    @staticmethod
    def parse_zone_info(data: str) -> Tuple[Optional[int], Optional[int]]:
        """
        Parse zone information from command data.
        
        Args:
            data: Data portion of zone command
            
        Returns:
            Tuple of (partition, zone) or (None, zone) for zone-only commands
        """
        if len(data) == 3:
            # Zone-only command (e.g., 609, 610)
            try:
                zone = int(data)
                return None, zone
            except ValueError:
                return None, None
        elif len(data) == 4:
            # Partition + zone command (e.g., 601, 602)
            try:
                partition = int(data[0])
                zone = int(data[1:4])
                return partition, zone
            except ValueError:
                return None, None
        else:
            return None, None
    
    @staticmethod
    def parse_user_info(data: str) -> Tuple[Optional[int], Optional[str]]:
        """
        Parse user information from user activity commands.
        
        Args:
            data: Data portion of user command (5 characters)
            
        Returns:
            Tuple of (partition, user_code) or (None, None)
        """
        if len(data) == 5:
            try:
                partition = int(data[0])
                user_code = data[1:5]
                return partition, user_code
            except ValueError:
                return None, None
        else:
            return None, None
    
    @staticmethod
    def describe_command(command: str, data: str = "") -> str:
        """
        Get human-readable description of a command with data.
        
        Args:
            command: 3-digit command code
            data: Optional data payload
            
        Returns:
            Human-readable description
        """
        info = IT100Protocol.get_command_info(command)
        if not info:
            return f"Unknown command: {command}"
        
        base_desc = f"{info.name}: {info.description}"
        
        # Add data interpretation for common commands
        if not data:
            return base_desc
        
        # Zone commands
        if command in ["601", "602", "603", "604"]:
            partition, zone = IT100Protocol.parse_zone_info(data)
            if partition and zone:
                return f"{base_desc} (Partition {partition}, Zone {zone:03d})"
        elif command in ["605", "606", "609", "610"]:
            _, zone = IT100Protocol.parse_zone_info(data)
            if zone:
                return f"{base_desc} (Zone {zone:03d})"
        
        # Partition commands
        elif command in ["650", "651", "652", "653", "654", "655", "656", "657", 
                        "658", "659", "660", "670", "671", "672", "673"]:
            if len(data) >= 1:
                try:
                    partition = int(data[0])
                    desc = f"{base_desc} (Partition {partition})"
                    # Special handling for armed mode
                    if command == "652" and len(data) >= 2:
                        mode_map = {"0": "Away", "1": "Stay", "2": "Away No Delay", "3": "Stay No Delay"}
                        mode = mode_map.get(data[1], f"Mode {data[1]}")
                        desc += f", {mode}"
                    return desc
                except ValueError:
                    pass
        
        # User activity commands
        elif command in ["700", "750"]:
            partition, user_code = IT100Protocol.parse_user_info(data)
            if partition and user_code:
                return f"{base_desc} (Partition {partition}, User {user_code})"
        
        # ACK command
        elif command == "500":
            return f"{base_desc} (Command {data})"
        
        # Add raw data if we couldn't interpret it
        return f"{base_desc} (Data: {data})"

# =============================================================================
# Convenience Functions
# =============================================================================

def create_poll_command() -> str:
    """Create a poll/keepalive command"""
    return IT100Protocol.encode_message("000")

def create_status_request() -> str:
    """Create a status request command"""
    return IT100Protocol.encode_message("001")

def create_arm_away_command(partition: int) -> str:
    """Create an arm away command"""
    if not 1 <= partition <= 8:
        raise ValueError("Partition must be 1-8")
    return IT100Protocol.encode_message("030", str(partition))

def create_arm_stay_command(partition: int) -> str:
    """Create an arm stay command"""
    if not 1 <= partition <= 8:
        raise ValueError("Partition must be 1-8")
    return IT100Protocol.encode_message("031", str(partition))

def create_disarm_command(partition: int, code: str) -> str:
    """Create a disarm command with access code"""
    if not 1 <= partition <= 8:
        raise ValueError("Partition must be 1-8")
    formatted_code = IT100Protocol.format_access_code(code)
    return IT100Protocol.encode_message("040", str(partition) + formatted_code)

def create_virtual_keypress(key: str) -> str:
    """Create a virtual keypad key press command"""
    # Convert common key names to hex codes
    key_map = {
        "0": "30", "1": "31", "2": "32", "3": "33", "4": "34",
        "5": "35", "6": "36", "7": "37", "8": "38", "9": "39",
        "*": "2A", "#": "23", "F": "46", "A": "41", "P": "50",
        "^": "5E", "<": "3C", ">": "3E", "=": "3D"
    }
    
    key_code = key_map.get(key.upper(), key)
    return IT100Protocol.encode_message("070", key_code)

# =============================================================================
# Example Usage
# =============================================================================

if __name__ == "__main__":
    # Example usage
    print("=== IT-100 Protocol Library Examples ===\n")
    
    # Create some commands
    poll_cmd = create_poll_command()
    status_cmd = create_status_request()
    arm_cmd = create_arm_away_command(1)
    disarm_cmd = create_disarm_command(1, "1234")
    
    print("Generated Commands:")
    print(f"Poll: {repr(poll_cmd)}")
    print(f"Status: {repr(status_cmd)}")
    print(f"Arm Away P1: {repr(arm_cmd)}")
    print(f"Disarm P1: {repr(disarm_cmd)}")
    
    # Decode some responses
    responses = [
        "50000025\r\n",  # ACK
        "609001A0\r\n",  # Zone 001 open
        "610001A1\r\n",  # Zone 001 restored
        "65218B\r\n",    # Partition 1 armed mode 2
    ]
    
    print("\nDecoded Responses:")
    for response in responses:
        cmd, data, valid = IT100Protocol.decode_message(response)
        desc = IT100Protocol.describe_command(cmd, data)
        print(f"{repr(response)} -> {desc} (Valid: {valid})")
    
    # Show command categories
    print("\nCommand Categories:")
    for category in CommandCategory:
        count = sum(1 for info in Commands.ALL_COMMANDS.values() 
                   if info.category == category)
        print(f"{category.value}: {count} commands")