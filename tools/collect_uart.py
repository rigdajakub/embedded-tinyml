#!/usr/bin/env python3
"""Zber akcelerometrickych vzoriek z UART-u do CSV pre tools/train_classifier.py."""

import argparse
import csv
import os
import sys
import time

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    raise SystemExit(
        "CHYBA: pyserial nie je nainstalovany. Spusti: pip install pyserial"
    )

# Drzat v zhode s tools/train_classifier.py
NAMES = ("POKOJ", "KLOPNUTIE", "TRASENIE")
LABEL_MAP = {
    "0": 0, "pokoj": 0, "still": 0,
    "1": 1, "klopnutie": 1, "klop": 1, "tap": 1,
    "2": 2, "trasenie": 2, "tras": 2, "shake": 2,
}
INT16_MIN = -32768
INT16_MAX = 32767


def parse_label(raw: str) -> str:
    key = raw.strip().lower()
    if key not in LABEL_MAP:
        raise ValueError(
            f"neznamy label '{raw}' (povolene: 0/1/2, POKOJ/KLOPNUTIE/TRASENIE, still/tap/shake)"
        )
    return NAMES[LABEL_MAP[key]]


def parse_sample_line(raw_bytes: bytes):
    """Rozparsuje riadok 'x,y,z' na (x, y, z) alebo vrati (None, dovod_zahodenia)."""
    if not raw_bytes.endswith(b"\n"):
        return None, "neuplny riadok bez konca riadku (timeout)"

    try:
        text = raw_bytes.decode("ascii").strip()
    except UnicodeDecodeError:
        return None, "neplatne ASCII bajty (zly baudrate alebo sum)"

    if not text:
        return None, "prazdny riadok"
    if text.startswith("#"):
        return None, "komentar"

    parts = text.split(",")
    if len(parts) != 3:
        return None, f"ocakavane 3 stlpce x,y,z, prislo {len(parts)}: '{text[:40]}'"

    try:
        x, y, z = (int(p.strip()) for p in parts)
    except ValueError:
        return None, f"nie su to cele cisla: '{text[:40]}'"

    if not all(INT16_MIN <= v <= INT16_MAX for v in (x, y, z)):
        return None, f"mimo int16_t (-32768..32767): ({x}, {y}, {z})"

    return (x, y, z), None


def do_list_ports() -> int:
    ports = list(list_ports.comports())
    if not ports:
        print("Nenasli sa ziadne seriove porty.")
        return 0
    for p in ports:
        desc = f" — {p.description}" if p.description else ""
        print(f"{p.device}{desc}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Zber dat z UART-u (x,y,z) do CSV (label,x,y,z) pre train_classifier.py."
    )
    parser.add_argument("--list-ports", action="store_true", help="Vypis dostupne seriove porty a skonci.")
    parser.add_argument("--port", help="Cesta k seriovemu portu (napr. /dev/ttyACM0 alebo /dev/pts/3).")
    parser.add_argument("--baud", type=int, default=115200, help="Baudrate (predvolene: 115200).")
    parser.add_argument("--label", help="Label pre aktualne nahravanie (POKOJ/KLOPNUTIE/TRASENIE alebo 0/1/2).")
    parser.add_argument("--out", help="Vystupny CSV subor.")
    parser.add_argument("--append", action="store_true", help="Pripojit riadky na koniec existujuceho CSV.")
    parser.add_argument("--count", type=int, default=0, help="Pocet platnych vzoriek (0 = do Ctrl+C).")
    parser.add_argument("--timeout", type=float, default=1.0, help="Timeout citania v sekundach (predvolene: 1.0).")
    parser.add_argument("--discard", type=int, default=0, help="Zahodit prvych N platnych vzoriek (stabilizacia).")
    parser.add_argument("--verbose-drops", action="store_true", help="Vypisat kazdy zahodeny riadok.")
    args = parser.parse_args()

    if args.list_ports:
        return do_list_ports()

    if not args.port or not args.label or not args.out:
        parser.error("treba zadat --port, --label a --out (alebo pouzi --list-ports).")

    if args.count < 0 or args.discard < 0:
        parser.error("--count a --discard nesmu byt zaporne.")

    try:
        label = parse_label(args.label)
    except ValueError as exc:
        raise SystemExit(f"CHYBA: {exc}") from exc

    parent_dir = os.path.dirname(args.out)
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)

    file_exists_nonempty = os.path.exists(args.out) and os.path.getsize(args.out) > 0
    mode = "a" if args.append else "w"
    need_header = not (args.append and file_exists_nonempty)

    saved = 0
    discarded = 0
    dropped = 0
    start_ts = time.monotonic()

    try:
        ser = serial.Serial(args.port, args.baud, timeout=args.timeout)
    except serial.SerialException as exc:
        raise SystemExit(f"CHYBA: nepodarilo sa otvorit port '{args.port}': {exc}") from exc

    print(
        f"Pripajam sa na {args.port} @ {args.baud} baud | label={label} | "
        f"vystup={args.out} ({'append' if args.append else 'novy'})"
    )
    print("Ukoncis cez Ctrl+C..." if args.count == 0 else f"Zbieram {args.count} platnych vzoriek (alebo Ctrl+C)...")

    try:
        with ser, open(args.out, mode, encoding="utf-8", newline="") as f:
            ser.reset_input_buffer()
            writer = csv.writer(f, lineterminator="\n")
            if need_header:
                writer.writerow(["label", "x", "y", "z"])
                f.flush()

            while args.count == 0 or saved < args.count:
                raw = ser.readline()
                if not raw:
                    continue

                sample, reason = parse_sample_line(raw)
                if sample is None:
                    dropped += 1
                    if args.verbose_drops or dropped <= 3:
                        print(f"  [zahodene #{dropped}] {reason}")
                    continue

                if discarded < args.discard:
                    discarded += 1
                    continue

                x, y, z = sample
                writer.writerow([label, x, y, z])
                saved += 1
                if saved % 8 == 0:
                    f.flush()
                    print(f"  ulozene: {saved} (zahodene riadky: {dropped})", end="\r", flush=True)

            f.flush()
    except KeyboardInterrupt:
        print("\nPrerusene pouzivatelom (Ctrl+C).")
    except serial.SerialException as exc:
        print(f"\nVAROVANIE: chyba serioveho portu: {exc}", file=sys.stderr)
        return 1
    finally:
        elapsed = time.monotonic() - start_ts
        print(
            f"\nHotovo za {elapsed:.1f} s | ulozene: {saved} | "
            f"zahodene (zle riadky): {dropped} | warmup zahodene: {discarded}"
        )

    return 0 if saved > 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
