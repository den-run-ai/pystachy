def f():
    acc = {"n": 0, "total": 0}
    for v in [1, 2.5, 4]:
        acc["n"] += 1
        acc["total"] += v
    print(acc, acc["total"] / acc["n"])

f()
