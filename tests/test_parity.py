#!/usr/bin/env python3
"""Test bitovej zhody medzi tools/train_classifier.py a C++ TinyClassifier<8>."""

from pathlib import Path
import random
import re
import subprocess
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
HEADER_PATH = REPO_ROOT / "include" / "tiny_classifier.hpp"
PROBE_BIN = REPO_ROOT / "build" / "parity_probe"
TOOLS_DIR = REPO_ROOT / "tools"

sys.path.insert(0, str(TOOLS_DIR))
import train_classifier  # noqa: E402


def load_cpp_neurons():
    text = HEADER_PATH.read_text(encoding="utf-8")
    match = re.search(r"kDefaultNeurons\s*\{\{(.*?)\}\};", text, re.DOTALL)
    if not match:
        raise AssertionError("Nepodarilo sa najst kDefaultNeurons v include/tiny_classifier.hpp")
    triples = re.findall(r"\{\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*\}", match.group(1))
    if len(triples) != 3:
        raise AssertionError(f"Ocakavane 3 neurony, naslo sa {len(triples)}")
    return [tuple(int(v) for v in t) for t in triples]


class TestPythonCppParity(unittest.TestCase):
    def test_default_neurons_int32_safe(self):
        neurons = load_cpp_neurons()
        self.assertTrue(
            train_classifier.check_int32_safety(neurons),
            f"kDefaultNeurons mozu pretiect int32_t: {neurons}",
        )

    def test_python_matches_cpp_bit_exact(self):
        self.assertTrue(
            PROBE_BIN.is_file(),
            f"Chyba {PROBE_BIN} — najprv spusti: cmake -S . -B build -G Ninja && cmake --build build",
        )
        neurons = load_cpp_neurons()
        rng = random.Random(123)

        samples = (
            [(0, 0, 0)] * 10
            + [(0, 0, 1000)] * 10
            + [(0, 0, 1000), (200, -150, 1600), (0, 0, 1000), (400, -350, 1400)] * 3
            + [(-32768, -32768, -32768), (32767, 32767, 32767)] * 8
            + [
                (rng.randint(-32768, 32767), rng.randint(-32768, 32767), rng.randint(-32768, 32767))
                for _ in range(200)
            ]
        )

        stdin_data = "".join(f"{x},{y},{z}\n" for x, y, z in samples)
        res = subprocess.run(
            [str(PROBE_BIN)],
            input=stdin_data,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(res.returncode, 0, f"parity_probe zlyhal: {res.stderr}")
        self.assertEqual(res.stderr, "", f"neocakavany stderr: {res.stderr}")

        cpp_rows = [
            tuple(int(v) for v in line.split(","))
            for line in res.stdout.strip().splitlines()
            if line.strip()
        ]

        w = train_classifier.WINDOW_SIZE
        expected_windows = [samples[i - w : i] for i in range(w, len(samples) + 1)]
        self.assertEqual(len(cpp_rows), len(expected_windows))

        for idx, (window, cpp_row) in enumerate(zip(expected_windows, cpp_rows)):
            spread, energy = train_classifier.extract_features(window)
            scores = tuple(ws * spread + we * energy + b for ws, we, b in neurons)
            cls = train_classifier.predict_int(neurons, spread, energy)
            py_row = (spread, energy, scores[0], scores[1], scores[2], cls)
            self.assertEqual(
                cpp_row,
                py_row,
                f"Rozdiel na okne #{idx}: cpp={cpp_row}, py={py_row}",
            )


if __name__ == "__main__":
    unittest.main()
