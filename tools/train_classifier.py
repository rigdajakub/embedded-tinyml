#!/usr/bin/env python3
import math
import random

WINDOW_SIZE = 8
QUANT_SCALE = 10_000  # prevod desatinnych vah na bezpecne int32_t
NAMES = ["POKOJ", "KLOPNUTIE", "TRASENIE"]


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


def main():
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

    # Kontrola scenarov z tests/test_tiny_classifier.cpp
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

    print("\n// Vloz do TinyClassifier v include/tiny_classifier.hpp:")
    print("static constexpr std::array<Neuron, 3> kDefaultNeurons{{")
    for idx, (ws, we, b) in enumerate(neurons):
        comma = "," if idx < 2 else ""
        print(f"    {{{ws}, {we}, {b}}}{comma} // {NAMES[idx]}")
    print("}};")


if __name__ == "__main__":
    main()
