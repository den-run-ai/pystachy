def make_ops():
    ops = {}
    ops["add"] = lambda a, b: a + b
    ops["mul"] = lambda a, b: a * b
    return ops

ops = make_ops()
print(ops["add"](2, 3), ops["mul"](2, 3), sorted(ops))
