#!/usr/bin/env python3
"""
TCP-based GRBL Simulator for UGS
Connect using TCP driver with: localhost:8888
"""

import socket
import threading
import re
import sys
import time
import math
from collections import deque

class GrblSimulator:
    def __init__(self):
        self.x = 0.0
        self.y = 0.0
        self.z = 0.0
        self.feed_rate = 1000
        self.spindle_speed = 0
        self.state = "Idle"
        self.rapid_rate = 5000  # mm/min for G0 moves

        # Movement simulation
        self.target_x = 0.0
        self.target_y = 0.0
        self.target_z = 0.0
        self.start_x = 0.0
        self.start_y = 0.0
        self.start_z = 0.0
        self.move_start_time = 0
        self.move_duration = 0
        self.is_moving = False

        # Command queue - commands wait here until executed
        self.motion_queue = deque()
        self.buffer_size = 15

    def update(self):
        """Called frequently to update position and start queued moves"""
        if self.is_moving:
            # Update position during movement
            elapsed = time.time() - self.move_start_time
            if elapsed >= self.move_duration:
                # Movement complete
                self.x = self.target_x
                self.y = self.target_y
                self.z = self.target_z
                self.is_moving = False
                # Check if more moves in queue
                if self.motion_queue:
                    self._execute_next_move()
                else:
                    self.state = "Idle"
        elif self.motion_queue:
            # Not moving but have queued commands - start next move
            self._execute_next_move()

    def _execute_next_move(self):
        """Start executing the next move from the queue"""
        if not self.motion_queue:
            return

        move = self.motion_queue.popleft()
        target_x, target_y, target_z, feed, is_rapid = move

        self.start_x = self.x
        self.start_y = self.y
        self.start_z = self.z
        self.target_x = target_x
        self.target_y = target_y
        self.target_z = target_z

        # Calculate distance
        distance = math.sqrt(
            (self.target_x - self.start_x)**2 +
            (self.target_y - self.start_y)**2 +
            (self.target_z - self.start_z)**2
        )

        if distance > 0.001:
            rate = self.rapid_rate if is_rapid else max(feed, 100)
            self.move_duration = (distance / rate) * 60  # Convert to seconds
            self.move_duration = max(self.move_duration, 0.05)  # Min 50ms
            self.move_duration = min(self.move_duration, 10.0)  # Max 10s
            self.move_start_time = time.time()
            self.is_moving = True
            self.state = "Run"
        else:
            # Tiny distance - instant move
            self.x = self.target_x
            self.y = self.target_y
            self.z = self.target_z

    def get_current_position(self):
        """Get interpolated current position during movement"""
        if not self.is_moving:
            return self.x, self.y, self.z

        elapsed = time.time() - self.move_start_time
        if elapsed >= self.move_duration:
            return self.target_x, self.target_y, self.target_z

        # Interpolate position
        progress = elapsed / self.move_duration
        curr_x = self.start_x + (self.target_x - self.start_x) * progress
        curr_y = self.start_y + (self.target_y - self.start_y) * progress
        curr_z = self.start_z + (self.target_z - self.start_z) * progress
        return curr_x, curr_y, curr_z

    def get_status(self):
        x, y, z = self.get_current_position()
        buf_available = self.buffer_size - len(self.motion_queue)
        return f"<{self.state}|MPos:{x:.3f},{y:.3f},{z:.3f}|FS:{self.feed_rate},{self.spindle_speed}|Bf:{buf_available},128>\r\n"

    def queue_motion(self, cmd, is_rapid=False):
        """Queue a motion command (non-blocking)"""
        # Parse target position
        x_match = re.search(r'X([-\d.]+)', cmd, re.IGNORECASE)
        y_match = re.search(r'Y([-\d.]+)', cmd, re.IGNORECASE)
        z_match = re.search(r'Z([-\d.]+)', cmd, re.IGNORECASE)

        # Get current target (for chained moves)
        if self.motion_queue:
            last = self.motion_queue[-1]
            base_x, base_y, base_z = last[0], last[1], last[2]
        elif self.is_moving:
            base_x, base_y, base_z = self.target_x, self.target_y, self.target_z
        else:
            base_x, base_y, base_z = self.x, self.y, self.z

        target_x = float(x_match.group(1)) if x_match else base_x
        target_y = float(y_match.group(1)) if y_match else base_y
        target_z = float(z_match.group(1)) if z_match else base_z

        self.motion_queue.append((target_x, target_y, target_z, self.feed_rate, is_rapid))

        # If not already moving, start
        if not self.is_moving:
            self._execute_next_move()

    def process_command(self, cmd):
        cmd = cmd.strip()
        if not cmd:
            return None

        # Status query
        if cmd == '?':
            return self.get_status()

        # Settings
        if cmd == '$$':
            return """$0=10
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
ok\r\n"""

        if cmd == '$I':
            return "[VER:1.1h.20190825:]\r\n[OPT:V,15,128]\r\nok\r\n"

        if cmd == '$G':
            return "[GC:G0 G54 G17 G21 G90 G94 M5 M9 T0 F0 S0]\r\nok\r\n"

        if cmd == '$N':
            return "$N0=\r\n$N1=\r\nok\r\n"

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

        if cmd == '$':
            return "[HLP:$$ $# $G $I $N $x=val $Nx=line $J=line $SLP $C $X $H ~ ! ? ctrl-x]\r\nok\r\n"

        if cmd == '$X':
            self.state = "Idle"
            return "[MSG:Caution: Unlocked]\r\nok\r\n"

        if cmd == '$H':
            self.x = 0
            self.y = 0
            self.z = 0
            self.target_x = 0
            self.target_y = 0
            self.target_z = 0
            self.motion_queue.clear()
            self.is_moving = False
            return "ok\r\n"

        # Jog command
        if cmd.startswith('$J='):
            f_match = re.search(r'F([\d.]+)', cmd)
            if f_match:
                self.feed_rate = float(f_match.group(1))
            self.queue_motion(cmd[3:], is_rapid=False)
            return "ok\r\n"

        # G-code / M-code commands
        if cmd and cmd[0] in 'GMSTFgmstf':
            # Parse feed rate
            f_match = re.search(r'F([\d.]+)', cmd)
            if f_match:
                self.feed_rate = float(f_match.group(1))

            s_match = re.search(r'S(\d+)', cmd)
            if s_match:
                self.spindle_speed = int(s_match.group(1))

            # Queue motion if coordinates present
            if re.search(r'[XYZ]', cmd, re.IGNORECASE):
                is_rapid = 'G0' in cmd.upper() or 'G00' in cmd.upper()
                self.queue_motion(cmd, is_rapid)

            return "ok\r\n"

        # Setting commands
        if cmd.startswith('$') and '=' in cmd:
            return "ok\r\n"

        return "ok\r\n"


def handle_client(conn, addr, simulator):
    print()
    print("=" * 50)
    print(f"  CONNECTED - Client {addr}")
    print("=" * 50)
    print()

    # Send GRBL greeting
    conn.send(b"\r\nGrbl 1.1h ['$' for help]\r\n")

    buffer = ""
    conn.setblocking(False)

    try:
        while True:
            # Update simulator state (process queue, update position)
            simulator.update()

            try:
                data = conn.recv(1024)
                if not data:
                    break
                buffer += data.decode('utf-8', errors='ignore')
            except BlockingIOError:
                pass
            except Exception:
                break

            # Handle status query (?) - real-time command, no newline needed
            while '?' in buffer:
                buffer = buffer.replace('?', '', 1)
                response = simulator.get_status()
                print(f">> {response.strip()}")
                conn.send(response.encode())

            # Process complete lines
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
                            conn.send(response.encode())

            time.sleep(0.001)

    except Exception as e:
        print(f"Error: {e}")
    finally:
        print()
        print("=" * 50)
        print(f"  DISCONNECTED - Client {addr}")
        print("=" * 50)
        print()
        conn.close()


def main():
    host = '0.0.0.0'
    port = 8888

    simulator = GrblSimulator()

    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((host, port))
    server.listen(1)

    print("=" * 50)
    print("GRBL TCP Simulator")
    print("=" * 50)
    print()
    print(f"Listening on port {port}")
    print()
    print("In UGS:")
    print("  1. Set Connection Driver to TCP (in Preferences)")
    print(f"  2. Enter port: localhost:{port}")
    print("  3. Click Connect")
    print()
    print("Press Ctrl+C to stop")
    print("=" * 50)
    print()

    try:
        while True:
            conn, addr = server.accept()
            handle_client(conn, addr, simulator)
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        server.close()


if __name__ == "__main__":
    main()
