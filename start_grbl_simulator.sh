#!/bin/bash
# GRBL Simulator startup script
# Creates virtual serial ports and runs the simulator

# Clean up any existing simulator
pkill -f grbl_simulator.py 2>/dev/null
pkill -f "socat.*ugs_grbl" 2>/dev/null
rm -f /tmp/ugs_grbl_* 2>/dev/null

# Create virtual serial port pair using socat
# This creates two linked ports: /tmp/ugs_grbl_sim and /tmp/ugs_grbl_ugs
socat -d -d pty,raw,echo=0,link=/tmp/ugs_grbl_sim pty,raw,echo=0,link=/tmp/ugs_grbl_ugs &
SOCAT_PID=$!
sleep 1

echo "========================================"
echo "GRBL Simulator"
echo "========================================"
echo ""
echo "Virtual serial port created!"
echo ""
echo "In UGS, use this port: /tmp/ugs_grbl_ugs"
echo ""
echo "Press Ctrl+C to stop"
echo "========================================"
echo ""

# Run the Python simulator connected to the socat port
python3 - << 'PYTHON_SCRIPT'
import os
import sys
import time
import re
import select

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
        if cmd == '\x18' or ord(cmd[0]) == 24 if cmd else False:
            self.state = "Idle"
            self.alarm = False
            return "Grbl 1.1h ['$' for help]\r\n"

        # Status query
        if cmd == '?':
            return self.get_status() + "\r\n"

        # Help
        if cmd == '$':
            return "[HLP:$$ $# $G $I $N $x=val $Nx=line $J=line $SLP $C $X $H ~ ! ? ctrl-x]\r\nok\r\n"

        # Settings
        if cmd == '$$':
            settings = "$0=10\n$1=25\n$2=0\n$3=0\n$4=0\n$5=0\n$6=0\n$10=1\n$11=0.010\n$12=0.002\n$13=0\n$20=0\n$21=0\n$22=0\n$23=0\n$24=25.000\n$25=500.000\n$26=250\n$27=1.000\n$30=1000\n$31=0\n$32=0\n$100=250.000\n$101=250.000\n$102=250.000\n$110=500.000\n$111=500.000\n$112=500.000\n$120=10.000\n$121=10.000\n$122=10.000\n$130=200.000\n$131=200.000\n$132=200.000\n"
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
            return "[G54:0.000,0.000,0.000]\r\n[G55:0.000,0.000,0.000]\r\n[G56:0.000,0.000,0.000]\r\n[G57:0.000,0.000,0.000]\r\n[G58:0.000,0.000,0.000]\r\n[G59:0.000,0.000,0.000]\r\n[G28:0.000,0.000,0.000]\r\n[G30:0.000,0.000,0.000]\r\n[G92:0.000,0.000,0.000]\r\n[TLO:0.000]\r\n[PRB:0.000,0.000,0.000:0]\r\nok\r\n"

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

        # G-code commands
        if cmd[0] in 'GMSTFgmstf':
            self._parse_gcode(cmd)
            return "ok\r\n"

        # Set setting
        if cmd.startswith('$') and '=' in cmd:
            return "ok\r\n"

        return "ok\r\n"

    def _parse_motion(self, cmd):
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
        if 'M3' in cmd.upper():
            self.spindle_on = True
        if 'M5' in cmd.upper():
            self.spindle_on = False
        s_match = re.search(r'S(\d+)', cmd)
        if s_match:
            self.spindle_speed = int(s_match.group(1))
        f_match = re.search(r'F(\d+)', cmd)
        if f_match:
            self.feed_rate = int(f_match.group(1))


def main():
    port_path = "/tmp/ugs_grbl_sim"

    # Wait for port to be available
    for _ in range(10):
        if os.path.exists(port_path):
            break
        time.sleep(0.5)

    if not os.path.exists(port_path):
        print(f"Error: Port {port_path} not found")
        sys.exit(1)

    fd = os.open(port_path, os.O_RDWR | os.O_NOCTTY)
    simulator = GrblSimulator()

    # Send greeting
    os.write(fd, b"\r\nGrbl 1.1h ['$' for help]\r\n")
    print("Simulator ready, waiting for commands...")

    buffer = ""
    try:
        while True:
            r, _, _ = select.select([fd], [], [], 0.1)
            if fd in r:
                try:
                    data = os.read(fd, 1024).decode('utf-8', errors='ignore')
                    if not data:
                        continue
                    buffer += data

                    # Process lines
                    while '\n' in buffer or '\r' in buffer:
                        idx = -1
                        for i, c in enumerate(buffer):
                            if c in '\r\n':
                                idx = i
                                break
                        if idx >= 0:
                            line = buffer[:idx]
                            buffer = buffer[idx+1:].lstrip('\r\n')
                            if line:
                                print(f"<< {line}")
                                response = simulator.process_command(line)
                                if response:
                                    print(f">> {response.strip()}")
                                    os.write(fd, response.encode())

                    # Single char commands
                    for char in ['?']:
                        while char in buffer:
                            buffer = buffer.replace(char, '', 1)
                            print(f"<< {char}")
                            response = simulator.process_command(char)
                            if response:
                                print(f">> {response.strip()}")
                                os.write(fd, response.encode())
                except Exception as e:
                    print(f"Error: {e}")
    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        os.close(fd)

if __name__ == "__main__":
    main()
PYTHON_SCRIPT

# Cleanup on exit
kill $SOCAT_PID 2>/dev/null
rm -f /tmp/ugs_grbl_* 2>/dev/null
