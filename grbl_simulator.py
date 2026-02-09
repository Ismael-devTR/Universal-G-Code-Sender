#!/usr/bin/env python3
"""
Simple GRBL Simulator for testing UGS
Creates a virtual serial port that responds to GRBL commands
"""

import os
import pty
import select
import sys
import time
import re

class GrblSimulator:
    def __init__(self):
        self.x = 0.0
        self.y = 0.0
        self.z = 0.0
        self.feed_rate = 1000
        self.spindle_speed = 0
        self.spindle_on = False
        self.state = "Idle"
        self.alarm = False

    def get_status(self):
        return f"<{self.state}|MPos:{self.x:.3f},{self.y:.3f},{self.z:.3f}|FS:{self.feed_rate},{self.spindle_speed}>"

    def process_command(self, cmd):
        cmd = cmd.strip()

        if not cmd:
            return None

        # Soft reset
        if cmd == '\x18':
            self.state = "Idle"
            self.alarm = False
            return "Grbl 1.1h ['$' for help]\r\n"

        # Status query
        if cmd == '?':
            return self.get_status() + "\r\n"

        # Help
        if cmd == '$':
            return "[HLP:$$ $# $G $I $N $x=val $Nx=line $J=line $SLP $C $X $H ~ ! ? ctrl-x]\r\n"

        # Settings
        if cmd == '$$':
            settings = """$0=10
$1=25
$2=0
$3=0
$4=0
$5=0
$6=0
$10=1
$11=0.010
$12=0.002
$13=0
$20=0
$21=0
$22=0
$23=0
$24=25.000
$25=500.000
$26=250
$27=1.000
$30=1000
$31=0
$32=0
$100=250.000
$101=250.000
$102=250.000
$110=500.000
$111=500.000
$112=500.000
$120=10.000
$121=10.000
$122=10.000
$130=200.000
$131=200.000
$132=200.000
"""
            return settings + "ok\r\n"

        # Build info
        if cmd == '$I':
            return "[VER:1.1h.20190825:]\r\n[OPT:V,15,128]\r\nok\r\n"

        # Parser state
        if cmd == '$G':
            return "[GC:G0 G54 G17 G21 G90 G94 M5 M9 T0 F0 S0]\r\nok\r\n"

        # Startup blocks
        if cmd == '$N':
            return "$N0=\r\n$N1=\r\nok\r\n"

        # Gcode parameters
        if cmd == '$#':
            return """[G54:0.000,0.000,0.000]
[G55:0.000,0.000,0.000]
[G56:0.000,0.000,0.000]
[G57:0.000,0.000,0.000]
[G58:0.000,0.000,0.000]
[G59:0.000,0.000,0.000]
[G28:0.000,0.000,0.000]
[G30:0.000,0.000,0.000]
[G92:0.000,0.000,0.000]
[TLO:0.000]
[PRB:0.000,0.000,0.000:0]
ok\r\n"""

        # Unlock
        if cmd == '$X':
            self.alarm = False
            self.state = "Idle"
            return "[MSG:Caution: Unlocked]\r\nok\r\n"

        # Home
        if cmd == '$H':
            self.x = 0
            self.y = 0
            self.z = 0
            self.state = "Idle"
            return "ok\r\n"

        # Jog command
        if cmd.startswith('$J='):
            self._parse_motion(cmd[3:])
            return "ok\r\n"

        # Cancel jog
        if cmd == '\x85':
            return "ok\r\n"

        # G-code commands
        if cmd.startswith('G') or cmd.startswith('M') or cmd.startswith('S') or cmd.startswith('F'):
            self._parse_gcode(cmd)
            return "ok\r\n"

        # Set setting
        if cmd.startswith('$') and '=' in cmd:
            return "ok\r\n"

        return "ok\r\n"

    def _parse_motion(self, cmd):
        # Parse X, Y, Z coordinates from command
        x_match = re.search(r'X([-\d.]+)', cmd, re.IGNORECASE)
        y_match = re.search(r'Y([-\d.]+)', cmd, re.IGNORECASE)
        z_match = re.search(r'Z([-\d.]+)', cmd, re.IGNORECASE)

        if x_match:
            self.x = float(x_match.group(1))
        if y_match:
            self.y = float(y_match.group(1))
        if z_match:
            self.z = float(z_match.group(1))

    def _parse_gcode(self, cmd):
        self._parse_motion(cmd)

        # Spindle control
        if 'M3' in cmd or 'M03' in cmd:
            self.spindle_on = True
        if 'M5' in cmd or 'M05' in cmd:
            self.spindle_on = False

        # Spindle speed
        s_match = re.search(r'S(\d+)', cmd)
        if s_match:
            self.spindle_speed = int(s_match.group(1))

        # Feed rate
        f_match = re.search(r'F(\d+)', cmd)
        if f_match:
            self.feed_rate = int(f_match.group(1))


def main():
    # Create pseudo-terminal
    master, slave = pty.openpty()
    slave_name = os.ttyname(slave)

    print(f"GRBL Simulator running on: {slave_name}")
    print(f"Use this port in UGS to connect")
    print("Press Ctrl+C to stop\n")

    simulator = GrblSimulator()

    # Send initial GRBL greeting
    os.write(master, b"\r\nGrbl 1.1h ['$' for help]\r\n")

    buffer = ""
    connected = False

    try:
        while True:
            # Check if data is available
            r, _, _ = select.select([master], [], [], 0.1)

            if master in r:
                try:
                    data = os.read(master, 1024).decode('utf-8', errors='ignore')
                    if not connected:
                        connected = True
                        print()
                        print("=" * 50)
                        print("  CONNECTED")
                        print("=" * 50)
                        print()
                    buffer += data

                    # Process complete lines
                    while '\n' in buffer or '\r' in buffer:
                        # Find line ending
                        idx = -1
                        for i, c in enumerate(buffer):
                            if c in '\r\n':
                                idx = i
                                break

                        if idx >= 0:
                            line = buffer[:idx]
                            buffer = buffer[idx+1:].lstrip('\r\n')

                            if line:
                                print(f"<< {repr(line)}")
                                response = simulator.process_command(line)
                                if response:
                                    print(f">> {repr(response)}")
                                    os.write(master, response.encode())

                    # Handle single character commands (?, !, ~)
                    for char in ['?', '!', '~', '\x18', '\x85']:
                        if char in buffer:
                            buffer = buffer.replace(char, '')
                            print(f"<< {repr(char)}")
                            response = simulator.process_command(char)
                            if response:
                                print(f">> {repr(response)}")
                                os.write(master, response.encode())

                except OSError:
                    pass

    except KeyboardInterrupt:
        print("\nSimulator stopped")
    finally:
        if connected:
            print()
            print("=" * 50)
            print("  DISCONNECTED")
            print("=" * 50)
            print()
        os.close(master)
        os.close(slave)


if __name__ == "__main__":
    main()
