#!/usr/bin/env python3
"""Automaticke testy pre tools/collect_uart.py (parser + virtualny UART + train_classifier)."""

import csv
import os
from pathlib import Path
import pty
import subprocess
import sys
import tempfile
import time
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
COLLECT_SCRIPT = TOOLS_DIR / "collect_uart.py"
TRAIN_SCRIPT = TOOLS_DIR / "train_classifier.py"

sys.path.insert(0, str(TOOLS_DIR))
import collect_uart  # noqa: E402


class TestCollectUartParsers(unittest.TestCase):
    def test_parse_label_aliases(self):
        self.assertEqual(collect_uart.parse_label("0"), "POKOJ")
        self.assertEqual(collect_uart.parse_label(" still "), "POKOJ")
        self.assertEqual(collect_uart.parse_label("POKOJ"), "POKOJ")
        self.assertEqual(collect_uart.parse_label("1"), "KLOPNUTIE")
        self.assertEqual(collect_uart.parse_label("klop"), "KLOPNUTIE")
        self.assertEqual(collect_uart.parse_label("tap"), "KLOPNUTIE")
        self.assertEqual(collect_uart.parse_label("2"), "TRASENIE")
        self.assertEqual(collect_uart.parse_label("trasenie"), "TRASENIE")
        self.assertEqual(collect_uart.parse_label("shake"), "TRASENIE")

    def test_parse_label_invalid(self):
        for bad in ("", "3", "skok"):
            with self.assertRaises(ValueError):
                collect_uart.parse_label(bad)

    def test_parse_sample_line_valid(self):
        self.assertEqual(
            collect_uart.parse_sample_line(b"12,-34,1000\r\n"),
            ((12, -34, 1000), None),
        )
        self.assertEqual(
            collect_uart.parse_sample_line(b" -32768 , 0 , 32767 \n"),
            ((-32768, 0, 32767), None),
        )

    def test_parse_sample_line_rejects_bad_inputs(self):
        bad_lines = [
            b"1,2,3",               # chyba koniec riadku \n
            b"\xff\xfe1,2,3\r\n",   # neplatne ASCII bajty
            b"   \r\n",             # prazdny riadok
            b"# komentar\r\n",      # komentar
            b"1,2\r\n",             # malo stlpcov
            b"1,2,3,4\r\n",         # vela stlpcov
            b",12,1000\r\n",        # odrezany riadok
            b"1.5,2,3\r\n",         # desatinne cislo
            b"32768,0,0\r\n",       # nad int16_t max
            b"-32769,0,0\r\n",      # pod int16_t min
        ]
        for raw in bad_lines:
            sample, reason = collect_uart.parse_sample_line(raw)
            self.assertIsNone(sample, f"mal byt zahodeny riadok: {raw!r}")
            self.assertTrue(reason, f"mal byt uvedeny dovod pre: {raw!r}")


class TestCollectUartEndToEnd(unittest.TestCase):
    def _run_capture(self, csv_path: Path, label: str, lines: list[bytes], count: int, append: bool):
        master, slave = pty.openpty()
        slave_name = os.ttyname(slave)
        cmd = [
            sys.executable,
            str(COLLECT_SCRIPT),
            "--port", slave_name,
            "--label", label,
            "--count", str(count),
            "--out", str(csv_path),
            "--timeout", "1.0",
        ]
        if append:
            cmd.append("--append")

        env = {**os.environ, "PYTHONUNBUFFERED": "1"}
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )
        try:
            startup_lines = []
            while True:
                line = proc.stdout.readline()
                if not line:
                    break
                startup_lines.append(line)
                if line.startswith("Zbieram "):
                    break

            self.assertIsNone(proc.poll(), f"collect_uart skoncil predcasne: {''.join(startup_lines)}")
            time.sleep(0.1)  # nech dobehne ser.reset_input_buffer()

            payload = b"".join(lines)
            view = memoryview(payload)
            while view:
                written = os.write(master, view)
                view = view[written:]

            rest_out, err = proc.communicate(timeout=10)
            return proc.returncode, "".join(startup_lines) + rest_out, err
        finally:
            for fd in (master, slave):
                try:
                    os.close(fd)
                except OSError:
                    pass

    def test_collect_append_and_train(self):
        bad = [
            b",12,1000\r\n",
            b"[BOOT] LSM6DSO OK\r\n",
            b"\xff\xfe1,2,3\r\n",
            b"99999,0,0\r\n",
        ]
        still = [b"0,0,1000\r\n", b"2,-2,1002\r\n"] * 8
        tap = [
            b"0,0,1000\r\n", b"0,0,1000\r\n", b"0,0,1000\r\n", b"120,-80,1650\r\n",
            b"0,0,1000\r\n", b"0,0,1000\r\n", b"0,0,1000\r\n", b"0,0,1000\r\n",
        ] * 2
        shake = [b"350,-300,1350\r\n", b"-350,300,650\r\n"] * 8

        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "dataset.csv"
            for label, samples, append in (
                ("POKOJ", still, False),
                ("KLOPNUTIE", tap, True),
                ("TRASENIE", shake, True),
            ):
                rc, out, err = self._run_capture(csv_path, label, bad + samples, count=16, append=append)
                self.assertEqual(rc, 0, f"chyba pri {label}: stdout={out!r} stderr={err!r}")
                self.assertIn("zahodene (zle riadky): 4", out)

            with csv_path.open("r", encoding="utf-8", newline="") as f:
                rows = list(csv.reader(f))

            self.assertEqual(len(rows), 1 + 3 * 16)
            self.assertEqual(rows[0], ["label", "x", "y", "z"])
            self.assertEqual(sum(1 for r in rows if r[0] == "label"), 1)
            for label in ("POKOJ", "KLOPNUTIE", "TRASENIE"):
                self.assertEqual(sum(1 for r in rows[1:] if r[0] == label), 16)

            train = subprocess.run(
                [sys.executable, str(TRAIN_SCRIPT), "--csv", str(csv_path)],
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertEqual(train.returncode, 0, f"train zlyhal: {train.stdout}\n{train.stderr}")
            self.assertIn("nacitane okna = 6", train.stdout)
            self.assertIn("Kontrola int32_t overflow (najhorsie int16_t vstupy): OK", train.stdout)


if __name__ == "__main__":
    unittest.main()
