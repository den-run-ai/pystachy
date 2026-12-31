fmts = ["{:>{w}}", "{:<{w}}|", "{:^{w}.{p}}"]
for f in fmts:
    print(repr(f.format("abcdef", w=8, p=3)))
