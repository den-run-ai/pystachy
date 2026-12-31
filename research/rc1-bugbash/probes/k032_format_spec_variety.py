vals = [1234567, -42, 3.5, 0.000123, 1e20]
for v in vals:
    print(f"{v:,}", f"{v:e}", f"{v:g}", f"{v:>12}", f"{v:+}")
