def f():
    d = {"a": 1, "b": 2}
    d["c"] = 0.5
    d["a"] += 1
    print(d, sum(d.values()), [type(v).__name__ for v in d.values()])

f()
