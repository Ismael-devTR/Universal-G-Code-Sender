#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import argparse
from pathlib import Path

def is_comment_or_blank(line: str) -> bool:
    s = line.strip()
    if not s:
        return True
    if s.startswith(";"):
        return True
    if s.startswith("(") and s.endswith(")"):
        return True
    return False

def pause_block(z_lift_mm: float, cool_minutes: float, spinup_seconds: float,
               retract_x_mm: float, retract_y_mm: float) -> str:
    cool_seconds = int(round(cool_minutes * 60))
    z = f"{z_lift_mm:g}"
    rx = f"{retract_x_mm:g}"
    ry = f"{retract_y_mm:g}"

    # Retract XY es relativo y reversible (sale y regresa al mismo punto).
    # Si retract_x/y = 0, no mete esos movimientos.
    retract_out = ""
    retract_back = ""
    if retract_x_mm != 0 or retract_y_mm != 0:
        retract_out = (
            "G91\n"
            f"G0 X{rx} Y{ry}    (retract XY)\n"
            "G90\n\n"
        )
        retract_back = (
            "G91\n"
            f"G0 X-{rx} Y-{ry}  (return XY)\n"
            "G90\n\n"
        )

    return (
        "\n(--- COOLING PAUSE AUTO ---)\n"
        "G91\n"
        f"G0 Z{z}            (lift Z)\n"
        "G90\n\n"
        + retract_out +
        "M5                 (router OFF)\n"
        f"G4 P{cool_seconds}         (cool {cool_minutes} min)\n\n"
        "M3                 (router ON)\n"
        f"G4 P{spinup_seconds:g}            (spin-up)\n\n"
        + retract_back +
        "G91\n"
        f"G0 Z-{z}           (return Z)\n"
        "G90\n"
        "(--- END PAUSE ---)\n\n"
    )

def main():
    ap = argparse.ArgumentParser(description="Inserta pausas automáticas (G4) en G-code para GRBL con router ON/OFF (relé).")
    ap.add_argument("input", help="Archivo .gcode de entrada")
    ap.add_argument("-o", "--output", help="Salida (default: <input>_pausas.gcode)")
    ap.add_argument("-n", "--every", type=int, default=2000, help="Inserta pausa cada N líneas contables (default: 2000)")
    ap.add_argument("--cool-minutes", type=float, default=5.0, help="Enfriamiento en minutos (default: 5)")
    ap.add_argument("--spinup-seconds", type=float, default=20.0, help="Espera al encender (default: 20)")
    ap.add_argument("--z-lift", type=float, default=8.0, help="Lift Z en mm antes de pausar (default: 8)")
    ap.add_argument("--retract-x", type=float, default=0.0, help="Retract X relativo (mm) antes de pausar (default: 0)")
    ap.add_argument("--retract-y", type=float, default=0.0, help="Retract Y relativo (mm) antes de pausar (default: 0)")
    ap.add_argument("--count-all-lines", action="store_true",
                    help="Cuenta TODAS las líneas (incluye comentarios/vacías). Default: ignora vacías y comentarios.")
    args = ap.parse_args()

    in_path = Path(args.input)
    if not in_path.exists():
        raise SystemExit(f"No existe: {in_path}")

    out_path = Path(args.output) if args.output else in_path.with_name(in_path.stem + "_pausas.gcode")

    block = pause_block(
        z_lift_mm=args.z_lift,
        cool_minutes=args.cool_minutes,
        spinup_seconds=args.spinup_seconds,
        retract_x_mm=args.retract_x,
        retract_y_mm=args.retract_y,
    )

    count = 0
    inserted = 0

    with in_path.open("r", encoding="utf-8", errors="ignore") as f_in, out_path.open("w", encoding="utf-8") as f_out:
        for line in f_in:
            f_out.write(line)

            if args.count_all_lines:
                count += 1
            else:
                if not is_comment_or_blank(line):
                    count += 1

            if args.every > 0 and count > 0 and (count % args.every == 0):
                f_out.write(block)
                inserted += 1

    print(f"OK -> {out_path}")
    print(f"Pausas insertadas: {inserted} | cada {args.every} líneas contables")
    print(f"Cool: {args.cool_minutes} min ({int(round(args.cool_minutes*60))}s) | Spin-up: {args.spinup_seconds}s | Z-lift: {args.z_lift}mm")
    if args.retract_x != 0 or args.retract_y != 0:
        print(f"Retract XY: X{args.retract_x}mm Y{args.retract_y}mm")

if __name__ == "__main__":
    main()
