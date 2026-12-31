def g(flag):
    return 3 if flag else 1.5

for f in (True, False):
    v = g(f)
    print(v, v * 2, v // 1, type(v).__name__, f"{v:.1f}")
