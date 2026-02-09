#!/usr/bin/env python3
"""
G-code Cooling Pause Inserter

Inserts cooling pauses into G-code files at regular intervals.
The pause can be either:
- G4 (dwell) - automatic resume after time
- M0 (program stop) - requires manual resume in UGS

Usage:
    python gcode_cooling_pause.py input.gcode output.gcode --lines 500 --pause 300

Options:
    --lines N     Insert pause every N lines of motion commands (default: 500)
    --pause SECS  Pause duration in seconds (default: 300 = 5 minutes)
    --mode        'dwell' for G4 auto-resume, 'stop' for M0 manual resume (default: dwell)
"""

import argparse
import re
import sys
from pathlib import Path


def is_motion_command(line: str) -> bool:
    """Check if line is a motion command (G0, G1, G2, G3)"""
    line = line.strip().upper()
    if not line or line.startswith('(') or line.startswith(';'):
        return False
    # Check for G0, G1, G2, G3, or lines with X/Y/Z coordinates
    if re.match(r'^G0*[0-3]\b', line):
        return True
    # Lines with coordinates but no explicit G command (modal G1)
    if re.search(r'[XYZ][-\d.]', line) and not line.startswith('$'):
        return True
    return False


def create_pause_block(pause_seconds: float, mode: str, pause_number: int) -> list:
    """Create G-code lines for a cooling pause"""
    lines = []
    lines.append(f"; === COOLING PAUSE #{pause_number} ({pause_seconds}s) ===")

    if mode == 'stop':
        # M0 - Program stop, requires manual resume
        lines.append("M5          ; Stop spindle")
        lines.append("G4 P1       ; Brief pause")
        lines.append(f"M0          ; PAUSE - Press resume in UGS after {pause_seconds/60:.1f} min")
        lines.append("M3          ; Restart spindle")
        lines.append("G4 P2       ; Wait for spindle")
    else:
        # G4 dwell - automatic resume
        # GRBL G4 uses seconds (some use milliseconds, check your firmware)
        lines.append("M5          ; Stop spindle for cooling")

        # Split long dwells into chunks (some controllers limit dwell time)
        remaining = pause_seconds
        chunk_size = 30  # 30 second chunks
        while remaining > 0:
            dwell = min(remaining, chunk_size)
            lines.append(f"G4 P{dwell:.1f}    ; Dwell {dwell}s")
            remaining -= chunk_size

        lines.append("M3          ; Restart spindle")
        lines.append("G4 P2       ; Wait for spindle to reach speed")

    lines.append("; === END COOLING PAUSE ===")
    lines.append("")
    return lines


def process_gcode(input_file: str, output_file: str,
                  lines_between_pauses: int, pause_seconds: float, mode: str):
    """Process G-code file and insert cooling pauses"""

    input_path = Path(input_file)
    if not input_path.exists():
        print(f"Error: Input file '{input_file}' not found")
        sys.exit(1)

    with open(input_path, 'r') as f:
        gcode_lines = f.readlines()

    output_lines = []
    motion_count = 0
    pause_count = 0
    total_motion = 0

    # First pass - count total motion commands
    for line in gcode_lines:
        if is_motion_command(line):
            total_motion += 1

    print(f"Input file: {input_file}")
    print(f"Total lines: {len(gcode_lines)}")
    print(f"Motion commands: {total_motion}")
    print(f"Pause every: {lines_between_pauses} motion commands")
    print(f"Pause duration: {pause_seconds}s ({pause_seconds/60:.1f} min)")
    print(f"Pause mode: {mode}")
    print(f"Expected pauses: {total_motion // lines_between_pauses}")
    print()

    # Add header comment
    output_lines.append(f"; Modified by gcode_cooling_pause.py")
    output_lines.append(f"; Cooling pause every {lines_between_pauses} motion commands")
    output_lines.append(f"; Pause duration: {pause_seconds}s ({pause_seconds/60:.1f} min)")
    output_lines.append(f"; Pause mode: {mode}")
    output_lines.append("")

    # Process each line
    for line in gcode_lines:
        # Check if we need to insert a pause BEFORE this motion command
        if is_motion_command(line):
            motion_count += 1

            # Insert pause after every N motion commands (but not at the very start)
            if motion_count > 0 and motion_count % lines_between_pauses == 0:
                pause_count += 1
                pause_lines = create_pause_block(pause_seconds, mode, pause_count)
                output_lines.extend(pause_lines)
                print(f"  Inserted pause #{pause_count} after motion command {motion_count}")

        output_lines.append(line.rstrip())

    # Write output
    with open(output_file, 'w') as f:
        f.write('\n'.join(output_lines))
        f.write('\n')

    print()
    print(f"Output file: {output_file}")
    print(f"Total pauses inserted: {pause_count}")
    print(f"Total cooling time: {pause_count * pause_seconds / 60:.1f} minutes")
    print("Done!")


def main():
    parser = argparse.ArgumentParser(
        description='Insert cooling pauses into G-code files',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Pause for 5 min every 500 motion commands (auto-resume)
  python gcode_cooling_pause.py job.gcode job_with_pauses.gcode --lines 500 --pause 300

  # Pause for 3 min every 1000 lines with manual resume
  python gcode_cooling_pause.py job.gcode job_paused.gcode --lines 1000 --pause 180 --mode stop
        """
    )

    parser.add_argument('input', help='Input G-code file')
    parser.add_argument('output', help='Output G-code file')
    parser.add_argument('--lines', type=int, default=500,
                        help='Insert pause every N motion commands (default: 500)')
    parser.add_argument('--pause', type=float, default=300,
                        help='Pause duration in seconds (default: 300 = 5 min)')
    parser.add_argument('--mode', choices=['dwell', 'stop'], default='dwell',
                        help='dwell=G4 auto-resume, stop=M0 manual resume (default: dwell)')

    args = parser.parse_args()

    if args.lines < 1:
        print("Error: --lines must be positive")
        sys.exit(1)

    if args.pause < 1:
        print("Error: --pause must be at least 1 second")
        sys.exit(1)

    process_gcode(args.input, args.output, args.lines, args.pause, args.mode)


if __name__ == '__main__':
    main()
