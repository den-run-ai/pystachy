def f():
    totals = {"x": 0, "y": 0}
    for k, v in [("x", 1), ("y", 2.5), ("x", 3)]:
        totals[k] += v
    print(totals)

f()
