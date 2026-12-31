def report():
    errors = []
    print(errors, len(errors), bool(errors))
    seen = set()
    print(len(seen), 3 in seen)
    cfg = {}
    print(cfg, "x" in cfg)

report()
