def f():
    groups = {}
    for k, v in [("a", 1), ("b", 2.5), ("a", 0.5)]:
        if k not in groups:
            groups[k] = []
        groups[k].append(v)
    print({k: sum(v) for k, v in groups.items()})

f()
