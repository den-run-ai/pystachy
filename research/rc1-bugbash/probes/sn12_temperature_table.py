def c_to_f(c):
    return c * 9 / 5 + 32

print(f"{'C':>5} {'F':>7}")
for c in range(-10, 41, 10):
    print(f"{c:>5} {c_to_f(c):>7.1f}")
