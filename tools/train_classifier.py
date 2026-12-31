#!/usr/bin/env python3
import argparse
import csv
import math
import random

WINDOW_SIZE = 8
QUANT_SCALE = 10_000  # prevod desatinnych vah na bezpecne int32_t
NAMES = ["POKOJ", "KLOPNUTIE", "TRASENIE"]
LABEL_MAP = {
    "0": 0, "pokoj": 0, "still": 0,
    "1": 1, "klopnutie": 1, "klop": 1, "tap": 1,
    "2": 2, "trasenie": 2, "tras": 2, "shake": 2,
}

INT32_MIN = -(1 << 31)
INT32_MAX = (1 << 31) - 1
MAX_DIFF_AXIS = 32767 - (-32768)                  # 65535
MAX_SPREAD = 3 * MAX_DIFF_AXIS                    # 196605
MAX_ENERGY = (WINDOW_SIZE - 1) * 3 * MAX_DIFF_AXIS  # 1376235


def extract_features(window):
    xs = [s[0] for s in window]
    ys = [s[1] for s in window]
    zs = [s[2] for s in window]
    spread = (max(xs) - min(xs)) + (max(ys) - min(ys)) + (max(zs) - min(zs))
    energy = sum(
        abs(window[i][0] - window[i - 1][0])
        + abs(window[i][1] - window[i - 1][1])
        + abs(window[i][2] - window[i - 1][2])
        for i in range(1, len(window))
    )
    return spread, energy


def random_gravity(rng):
    gx, gy, gz = rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)
    norm = math.sqrt(gx * gx + gy * gy + gz * gz) or 1.0
    k = rng.uniform(980, 1020) / norm
    return int(round(gx * k)), int(round(gy * k)), int(round(gz * k))


def make_still(rng):
    bx, by, bz = random_gravity(rng)
    n = rng.randint(1, 10)
    return [
        (bx + rng.randint(-n, n), by + rng.randint(-n, n), bz + rng.randint(-n, n))
        for _ in range(WINDOW_SIZE)
    ]


def make_tap(rng):
    bx, by, bz = random_gravity(rng)
    n = rng.randint(1, 8)
    w = [
        (bx + rng.randint(-n, n), by + rng.randint(-n, n), bz + rng.randint(-n, n))
        for _ in range(WINDOW_SIZE)
    ]
    k = rng.randint(0, WINDOW_SIZE - 1)
    x, y, z = w[k]
    dx = rng.choice([-1, 1]) * rng.randint(0, 250)
    dy = rng.choice([-1, 1]) * rng.randint(0, 250)
    dz = rng.choice([-1, 1]) * rng.randint(200, 900)
    w[k] = (x + dx, y + dy, z + dz)
    return w


def make_shake(rng):
    bx, by, bz = random_gravity(rng)
    ax, ay, az = rng.randint(150, 550), rng.randint(100, 450), rng.randint(150, 550)
    sign = rng.choice([-1, 1])
    w = []
    for _ in range(WINDOW_SIZE):
        w.append((
            bx + sign * int(ax * rng.uniform(0.6, 1.3)),
            by - sign * int(ay * rng.uniform(0.6, 1.3)),
            bz + sign * int(az * rng.uniform(0.6, 1.3)),
        ))
        sign = -sign
    return w


def make_dataset(rng, per_class):
    xs, ys = [], []
    for _ in range(per_class):
        for label, gen in enumerate((make_still, make_tap, make_shake)):
            xs.append(extract_features(gen(rng)))
            ys.append(label)
    return xs, ys


def parse_label(raw):
    key = raw.strip().lower()
    if key not in LABEL_MAP:
        raise ValueError(f"neznamy label '{raw}' (povolene: 0/1/2, POKOJ/KLOPNUTIE/TRASENIE)")
    return LABEL_MAP[key]


def load_csv_windows(path, stride):
    if stride < 1:
        raise SystemExit("CHYBA: --stride musi byt aspon 1.")

    runs = []
    cur_label = None
    cur_samples = []

    with open(path, "r", encoding="utf-8", newline="") as f:
        lines = (
            line for line in f
            if line.strip() and not line.lstrip().startswith("#")
        )
        reader = csv.reader(lines)
        for row_idx, row in enumerate(reader, start=1):
            if len(row) != 4:
                raise SystemExit(
                    f"CHYBA CSV (riadok {row_idx}): ocakavane 4 stlpce label,x,y,z, naslo sa {len(row)}."
                )
            if row_idx == 1 and row[0].strip().lower() == "label":
                continue
            try:
                label = parse_label(row[0])
                x = int(row[1].strip())
                y = int(row[2].strip())
                z = int(row[3].strip())
            except ValueError as exc:
                raise SystemExit(f"CHYBA CSV (riadok {row_idx}): {exc}") from exc

            if not all(-32768 <= v <= 32767 for v in (x, y, z)):
                raise SystemExit(
                    f"CHYBA CSV (riadok {row_idx}): hodnota mimo rozsahu int16_t (-32768..32767)."
                )

            if label != cur_label:
                if cur_samples:
                    runs.append((cur_label, cur_samples))
                cur_label = label
                cur_samples = []
            cur_samples.append((x, y, z))

    if cur_samples:
        runs.append((cur_label, cur_samples))

    xs, ys = [], []
    for label, samples in runs:
        for start in range(0, len(samples) - WINDOW_SIZE + 1, stride):
            xs.append(extract_features(samples[start:start + WINDOW_SIZE]))
            ys.append(label)

    if not xs:
        raise SystemExit(
            f"CHYBA CSV: z '{path}' nevzniklo ziadne {WINDOW_SIZE}-vzorkove okno."
        )
    return xs, ys


def split_stratified(xs, ys, rng, train_ratio=0.7):
    by_class = {0: [], 1: [], 2: []}
    for x, y in zip(xs, ys):
        by_class[y].append(x)

    x_tr, y_tr, x_te, y_te = [], [], [], []
    for c in (0, 1, 2):
        items = by_class[c]
        if len(items) < 2:
            raise SystemExit(
                f"CHYBA: trieda {NAMES[c]} ma len {len(items)} okno/okien "
                f"(treba aspon 2 pre train/test rozdelenie)."
            )
        rng.shuffle(items)
        n_tr = int(round(len(items) * train_ratio))
        n_tr = max(1, min(len(items) - 1, n_tr))
        for f in items[:n_tr]:
            x_tr.append(f)
            y_tr.append(c)
        for f in items[n_tr:]:
            x_te.append(f)
            y_te.append(c)
    return x_tr, y_tr, x_te, y_te


def fit_standardizer(xs):
    n = len(xs)
    mu_s = sum(f[0] for f in xs) / n
    mu_e = sum(f[1] for f in xs) / n
    sd_s = math.sqrt(sum((f[0] - mu_s) ** 2 for f in xs) / n) or 1.0
    sd_e = math.sqrt(sum((f[1] - mu_e) ** 2 for f in xs) / n) or 1.0
    return mu_s, sd_s, mu_e, sd_e


def train_softmax(xs_norm, ys, epochs=2000, lr=1.5, l2=1e-4):
    w = [[0.0, 0.0, 0.0] for _ in range(3)]
    n = len(xs_norm)
    for _ in range(epochs):
        g = [[0.0, 0.0, 0.0] for _ in range(3)]
        for (s, e), y in zip(xs_norm, ys):
            logits = [w[c][0] * s + w[c][1] * e + w[c][2] for c in range(3)]
            m = max(logits)
            exps = [math.exp(v - m) for v in logits]
            inv = 1.0 / sum(exps)
            for c in range(3):
                d = exps[c] * inv - (1.0 if c == y else 0.0)
                g[c][0] += d * s
                g[c][1] += d * e
                g[c][2] += d
        for c in range(3):
            w[c][0] -= lr * (g[c][0] / n + l2 * w[c][0])
            w[c][1] -= lr * (g[c][1] / n + l2 * w[c][1])
            w[c][2] -= lr * (g[c][2] / n)
    return w


def predict_int(neurons, spread, energy):
    sc = [ws * spread + we * energy + b for ws, we, b in neurons]
    if sc[2] > sc[1] and sc[2] > sc[0]:
        return 2
    if sc[1] > sc[0]:
        return 1
    return 0


def check_int32_safety(neurons):
    all_ok = True
    for idx, (ws, we, b) in enumerate(neurons):
        t1_min, t1_max = min(0, ws * MAX_SPREAD), max(0, ws * MAX_SPREAD)
        t2_min, t2_max = min(0, we * MAX_ENERGY), max(0, we * MAX_ENERGY)
        s12_min, s12_max = t1_min + t2_min, t1_max + t2_max
        tot_min, tot_max = s12_min + b, s12_max + b
        checks = (ws, we, b, t1_min, t1_max, t2_min, t2_max, s12_min, s12_max, tot_min, tot_max)
        if not all(INT32_MIN <= v <= INT32_MAX for v in checks):
            all_ok = False
            print(f"VAROVANIE: trieda {NAMES[idx]} moze pretiect int32_t! [{tot_min}, {tot_max}]")
    if all_ok:
        print("Kontrola int32_t overflow (najhorsie int16_t vstupy): OK")
    return all_ok


def main():
    parser = argparse.ArgumentParser(description="Trening 3-triedoveho int32 klasifikatora.")
    parser.add_argument("--csv", help="Cesta k CSV suboru vo formate: label,x,y,z")
    parser.add_argument("--stride", type=int, default=WINDOW_SIZE,
                        help="Posun okna v CSV rezime (predvolene: 8)")
    parser.add_argument("--seed", type=int, default=42,
                        help="Seed pre train/test split v CSV rezime")
    args = parser.parse_args()

    if args.csv:
        xs, ys = load_csv_windows(args.csv, args.stride)
        counts = [sum(1 for y in ys if y == c) for c in range(3)]
        print(f"CSV '{args.csv}': nacitane okna = {len(xs)} "
              f"(POKOJ={counts[0]}, KLOPNUTIE={counts[1]}, TRASENIE={counts[2]}, stride={args.stride})")
        x_tr, y_tr, x_te, y_te = split_stratified(xs, ys, random.Random(args.seed))
    else:
        x_tr, y_tr = make_dataset(random.Random(42), per_class=100)
        x_te, y_te = make_dataset(random.Random(99), per_class=100)

    mu_s, sd_s, mu_e, sd_e = fit_standardizer(x_tr)
    x_tr_norm = [((s - mu_s) / sd_s, (e - mu_e) / sd_e) for s, e in x_tr]
    w_norm = train_softmax(x_tr_norm, y_tr)

    # Prepocet z normalizovanych vah spat na surove spread/energy a kvantizacia
    neurons = []
    for ws, we, b in w_norm:
        raw_ws = ws / sd_s
        raw_we = we / sd_e
        raw_b = b - (ws * mu_s / sd_s) - (we * mu_e / sd_e)
        neurons.append((
            int(round(raw_ws * QUANT_SCALE)),
            int(round(raw_we * QUANT_SCALE)),
            int(round(raw_b * QUANT_SCALE)),
        ))

    ok = sum(predict_int(neurons, s, e) == y for (s, e), y in zip(x_te, y_te))
    print(f"Test presnost (int32): {ok}/{len(y_te)} ({100.0 * ok / len(y_te):.1f}%)")

    if args.csv:
        for c in range(3):
            cls_items = [(f, y) for f, y in zip(x_te, y_te) if y == c]
            cls_ok = sum(predict_int(neurons, f[0], f[1]) == y for f, y in cls_items)
            print(f"  {NAMES[c]:10s}: {cls_ok}/{len(cls_items)}")
    else:
        cases = [
            ("POKOJ (rovno)", 9, 9, 0),
            ("POKOJ (naklon)", 16, 54, 0),
            ("KLOPNUTIE (stred)", 580, 1160, 1),
            ("KLOPNUTIE (koniec)", 587, 632, 1),
            ("TRASENIE", 2280, 13680, 2),
        ]
        for title, s, e, exp in cases:
            pred = predict_int(neurons, s, e)
            status = "OK" if pred == exp else "CHYBA"
            print(f"  {title:20s} -> {NAMES[pred]:10s} [{status}]")

    safe = check_int32_safety(neurons)

    print("\n// Vloz do TinyClassifier v include/tiny_classifier.hpp:")
    print("static constexpr std::array<Neuron, 3> kDefaultNeurons{{")
    for idx, (ws, we, b) in enumerate(neurons):
        comma = "," if idx < 2 else ""
        print(f"    {{{ws}, {we}, {b}}}{comma} // {NAMES[idx]}")
    print("}};")

    if not safe:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
