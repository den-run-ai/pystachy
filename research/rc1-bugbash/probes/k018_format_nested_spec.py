w = 8
for spec in ["{:^{w}}", "{:>{w}.2f}", "{:{fill}<{w}}"]:
    print("[" + spec.format(3.14159, w=w, fill="*") + "]")
