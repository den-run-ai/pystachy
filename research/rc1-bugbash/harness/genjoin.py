"""Generate fuzz probes over int|float joined items (v0.15 inferred unions).

Usage: python3.13 -I genjoin.py OUTDIR COUNT SEED
Each program builds joined containers without annotations, then prints ~40 random
expressions over their items, each guarded so an exception prints its type and message.
"""
import os
import random
import sys

outdir, count, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
rng = random.Random(seed)
os.makedirs(outdir, exist_ok=True)

BIN = ["+", "-", "*", "/", "//", "%"]
CMP = ["<", "<=", "==", "!=", ">", ">="]


def ints():
    return [rng.choice([0, 1, -1, 2, 3, -3, 7, -7, 10, 12, 25, -40, 50]) for _ in range(3)]


def floats():
    return [rng.choice([0.0, -0.0, 0.5, -0.5, 1.0, 2.5, -2.5, 3.75, 0.1, 1e-3, 7.0, -12.25, 100.5]) for _ in range(3)]


def expr(a, b):
    k = rng.randrange(10)
    if k < 5:
        return f"{a} {rng.choice(BIN)} {b}"
    if k == 5:
        return f"{a} {rng.choice(CMP)} {b}"
    if k == 6:
        return f"round({a})"
    if k == 7:
        return f"(abs({a}), -{a}, int({a}), float({a}))"
    if k == 8:
        return f"(min({a}, {b}), max({a}, {b}))"
    return f"({a} {rng.choice(BIN)} {b}) {rng.choice(BIN)} {rng.choice(['2', '0.5', '3', '-1'])}"


for n in range(count):
    iv = ints()
    fv = floats()
    lines = ["def main():"]
    lines.append(f"    xs = {iv}")
    for f in fv:
        lines.append(f"    xs.append({f!r})")
    lines.append(f"    d = {{'p': {iv[0]}, 'q': {iv[1]}}}")
    lines.append(f"    d['r'] = {fv[0]!r}")
    lines.append(f"    d['p'] += {fv[1]!r}")
    lines.append("    print(xs, d)")
    names = [f"xs[{i}]" for i in range(6)] + ["d['p']", "d['q']", "d['r']"]
    for i in range(40):
        a, b = rng.choice(names), rng.choice(names)
        lines += ["    try:", f"        print({i}, {expr(a, b)})", "    except Exception as e:", f"        print({i}, type(e).__name__, e)"]
    lines.append(f"    v = {iv[2]} if len(xs) > {rng.randrange(4, 9)} else {fv[2]!r}")
    lines.append("    w = xs[1] if v else xs[4]")
    for i in range(40, 48):
        a, b = rng.choice(["v", "w"] + names[:3]), rng.choice(["v", "w"] + names[3:6])
        lines += ["    try:", f"        print({i}, {expr(a, b)})", "    except Exception as e:", f"        print({i}, type(e).__name__, e)"]
    lines.append("    print(sum(xs), sorted(xs), max(xs), min(xs))")
    lines.append("")
    lines.append("")
    lines.append("main()")
    with open(os.path.join(outdir, f"fz{seed}_{n:03d}.py"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
print(count)
