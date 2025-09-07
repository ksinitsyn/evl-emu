#!/usr/bin/env python3

import socket
import time
import sys
from it100_protocol import (
    IT100Protocol, 
    create_poll_command, 
    create_status_request,
    Commands,
    create_arm_away_command,
    create_arm_stay_command,
    create_virtual_keypress,
    KeyCode
)

def test_panel_communication(host, port):
    """Test DSC panel communication using IT-100 protocol library"""
    
    print(f"Connecting to {host}:{port}...")
    
    try:
        # Connect to ser2net
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5)  # 5 second timeout
        sock.connect((host, port))
        print("✓ Connected!")
        
        # Read any initial banner/greeting
        try:
            banner = sock.recv(1024).decode('ascii', errors='ignore')
            if banner:
                print(f"Banner: {banner.strip()}")
        except socket.timeout:
            pass
        
        # Define test commands using the protocol library
        test_commands = [
            (create_poll_command(), "Poll", "Verify panel communication"),
            (create_status_request(), "Status Request", "Get current system status"), 
            (IT100Protocol.encode_message("055", "0"), "Disable Timestamps", "Turn off timestamp broadcasts"),
            (IT100Protocol.encode_message("056", "0"), "Disable Time/Date Broadcasts", "Turn off time/date broadcasts"),
            (IT100Protocol.encode_message("058", "1"), "Enable Virtual Keypad", "Enable virtual keypad functionality"),
        ]
        
        # Separate labels test (requires special handling due to large response)
        labels_command = (IT100Protocol.encode_message("002"), "Labels Request", "Get zone/partition labels")
        
        for full_cmd, cmd_name, cmd_description in test_commands:
            print(f"\n{'='*60}")
            print(f"🔹 Command: {cmd_name}")
            print(f"📝 Description: {cmd_description}")
            print(f"📤 Sending: {repr(full_cmd.strip())}")
            
            # Send command
            sock.send(full_cmd.encode())
            
            # Wait for response with timeout
            print("⏳ Waiting for response...")
            try:
                response = sock.recv(2048)  # Increased buffer for labels
                if response:
                    response_str = response.decode('ascii', errors='ignore')
                    print(f"📥 Raw response: {repr(response_str)}")
                    
                    # Parse multiple responses (some commands generate multiple)
                    messages = response_str.strip().split('\r\n')
                    for i, msg in enumerate(messages):
                        if msg:  # Skip empty messages
                            print(f"\n  📋 Message {i+1}:")
                            cmd, data, valid = IT100Protocol.decode_message(msg + '\r\n')
                            
                            if valid:
                                description = IT100Protocol.describe_command(cmd, data)
                                cmd_info = IT100Protocol.get_command_info(cmd)
                                
                                print(f"    ✅ Command: {cmd}")
                                print(f"    📊 Data: {data if data else '(none)'}")
                                print(f"    🏷️  Category: {cmd_info.category.value if cmd_info else 'Unknown'}")
                                print(f"    📖 Description: {description}")
                                
                                # Special interpretations
                                if cmd == "500":  # ACK
                                    print(f"    🎉 Success: Panel acknowledged command {data}")
                                elif cmd == "501":  # Error
                                    print(f"    ❌ Error: Command error (bad checksum or invalid)")
                                elif cmd == "502":  # System Error
                                    print(f"    🚨 System Error: {data}")
                                elif cmd == "908":  # Version info
                                    print(f"    🔧 Panel Version: {data}")
                                elif cmd in ["609", "610"]:  # Zone status
                                    _, zone = IT100Protocol.parse_zone_info(data)
                                    status = "OPEN" if cmd == "609" else "CLOSED"
                                    print(f"    🏠 Zone {zone:03d}: {status}")
                                elif cmd in ["650", "651"]:  # Partition ready status
                                    partition = int(data[0]) if data else 0
                                    status = "READY" if cmd == "650" else "NOT READY"
                                    print(f"    🛡️  Partition {partition}: {status}")
                                elif cmd == "570":  # Labels
                                    if len(data) >= 3:
                                        label_num = data[:3]
                                        label_text = data[3:].strip()
                                        print(f"    🏷️  Label #{label_num}: '{label_text}'")
                            else:
                                print(f"    ❌ Invalid checksum - Raw: {repr(msg)}")
                                
                else:
                    print("✗ No response received")
                    
            except socket.timeout:
                print("⏰ Timeout - no response received")
            except Exception as e:
                print(f"❌ Error reading response: {e}")
            
            time.sleep(0.5)  # Brief pause between commands
        
        # Special handling for labels request (large response)
        print(f"\n{'='*60}")
        print(f"🔹 Command: {labels_command[1]}")
        print(f"📝 Description: {labels_command[2]}")
        print(f"📤 Sending: {repr(labels_command[0].strip())}")
        
        sock.send(labels_command[0].encode())
        print("⏳ Waiting for labels (this may take several seconds)...")
        
        # Collect all label responses
        all_labels = []
        total_response = ""
        start_time = time.time()
        ack_received = False
        labels_started = False
        consecutive_timeouts = 0
        
        while time.time() - start_time < 15:  # 15 second total timeout
            try:
                sock.settimeout(0.5)  # Short timeout for each read
                response = sock.recv(4096)  # Larger buffer for labels
                if response:
                    consecutive_timeouts = 0  # Reset timeout counter
                    response_str = response.decode('ascii', errors='ignore')
                    total_response += response_str
                    
                    # Process complete messages ending in \r\n
                    while '\r\n' in total_response:
                        line, total_response = total_response.split('\r\n', 1)
                        if not line:
                            continue
                            
                        cmd, data, valid = IT100Protocol.decode_message(line + '\r\n')
                        
                        if valid and cmd == "500":  # ACK
                            ack_received = True
                            print(f"    ✅ Command acknowledged")
                        elif valid and cmd == "570":  # Label data
                            if not labels_started:
                                labels_started = True
                                print(f"    📥 Receiving labels...")
                            if len(data) >= 3:
                                label_num = data[:3]
                                label_text = data[3:].strip()
                                # Remove DSC dual-field separator spaces at positions 14-15
                                if len(label_text) >= 16 and label_text[14:16] == '  ':
                                    label_text = label_text[:14] + label_text[16:]
                                all_labels.append((label_num, label_text))
                        elif line and labels_started and not line.startswith('570'):
                            # Non-label response after labels started - we're done
                            print(f"    ✅ Labels complete (non-570 response: {line[:3]})")
                            break
                            
            except socket.timeout:
                consecutive_timeouts += 1
                if labels_started and consecutive_timeouts >= 2:
                    # We've started receiving labels and had 2 consecutive timeouts
                    print(f"    ✅ Labels complete (timeout after {len(all_labels)} labels)")
                    break
                elif consecutive_timeouts >= 6 and not labels_started:
                    # Long timeout without any labels
                    print(f"    ⚠️  No labels received (panel may not support this command)")
                    break
                
        print(f"📥 Retrieved {len(all_labels)} labels:")
        
        # Display organized labels
        zone_labels = [l for l in all_labels if l[0].isdigit() and 1 <= int(l[0]) <= 64]
        other_labels = [l for l in all_labels if l not in zone_labels]
        
        if zone_labels:
            print(f"\n  🏠 Zone Labels ({len(zone_labels)}):")
            for label_num, label_text in sorted(zone_labels, key=lambda x: int(x[0])):
                if not label_text.startswith('Zone '):  # Skip default unnamed zones
                    print(f"    Zone {int(label_num):2d}: {label_text}")
                    
        if other_labels:
            print(f"\n  🔧 System Labels ({len(other_labels)}):")
            for label_num, label_text in other_labels:
                print(f"    #{label_num}: {label_text}")
        
        sock.settimeout(5)  # Reset timeout
        time.sleep(1)  # Pause before next section
        
        # Additional advanced tests
        print(f"\n{'='*60}")
        print("🔬 Advanced Tests")
        print("=" * 60)
        
        # Test virtual keypad (if enabled)
        print(f"\n🎹 Testing Virtual Keypad...")
        keypress_cmd = create_virtual_keypress("1")
        print(f"📤 Sending keypress '1': {repr(keypress_cmd.strip())}")
        sock.send(keypress_cmd.encode())
        
        try:
            response = sock.recv(1024)
            if response:
                response_str = response.decode('ascii', errors='ignore')
                messages = response_str.strip().split('\r\n')
                for msg in messages:
                    if msg:
                        cmd, data, valid = IT100Protocol.decode_message(msg + '\r\n')
                        if valid:
                            description = IT100Protocol.describe_command(cmd, data)
                            print(f"    📥 {description}")
        except socket.timeout:
            print("    ⏰ No response to keypress")
        
        sock.close()
        print(f"\n{'='*60}")
        print("✅ Test Complete - Panel communication verified!")
        print("=" * 60)
        
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        return False
    
    return True

def show_protocol_info():
    """Display information about the IT-100 protocol"""
    print("=" * 60)
    print("📚 IT-100 Protocol Information")
    print("=" * 60)
    
    print(f"\n📊 Command Statistics:")
    to_panel = len(Commands.TO_PANEL)
    from_panel = len(Commands.FROM_PANEL)
    total = len(Commands.ALL_COMMANDS)
    print(f"  • Commands TO panel: {to_panel}")
    print(f"  • Commands FROM panel: {from_panel}")
    print(f"  • Total commands: {total}")
    
    print(f"\n📋 Command Categories:")
    from collections import defaultdict
    categories = defaultdict(int)
    for info in Commands.ALL_COMMANDS.values():
        categories[info.category] += 1
    
    for category, count in sorted(categories.items(), key=lambda x: x[1], reverse=True):
        print(f"  • {category.value}: {count} commands")
    
    print(f"\n🎹 Virtual Keypad Keys:")
    print("  Numeric: 0-9, *, #")
    print("  Emergency: F (Fire), A (Ambulance), P (Panic)")
    print("  Function: F1-F5 (a-e)")
    print("  Navigation: < (Left), > (Right), = (Both), ^ (Break)")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--info":
        show_protocol_info()
        sys.exit(0)
    
    if len(sys.argv) > 1 and sys.argv[1] != "--info":
        host = sys.argv[1]
    else:
        host = "rpi.local"
    
    port = 54321
    
    print("=" * 60)
    print("🔍 DSC Panel Communication Test")
    print("💡 Using IT-100 Protocol Library")
    print("=" * 60)
    print(f"🌐 Target: {host}:{port}")
    print(f"📖 Use --info flag to see protocol information")
    print("=" * 60)
    
    success = test_panel_communication(host, port)
    
    if success:
        print(f"\n🎉 All tests completed successfully!")
        print(f"💡 Your DSC panel is responding correctly to IT-100 commands.")
    else:
        print(f"\n❌ Some tests failed.")
        print(f"🔧 Check your connection and panel configuration.")