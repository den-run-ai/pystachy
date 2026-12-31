vals = [0.0, -0.0, 1.5, 2.5, 1e-7, 123456789.0, float("inf"), float("nan")]
for t in ["{:.0f}", "{:g}", "{:.3}", "{:+.1e}", "{:>8.2%}"]:
    print(t, [t.format(v) for v in vals])
