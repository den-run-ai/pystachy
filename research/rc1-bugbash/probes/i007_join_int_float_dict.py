def prices():
    d = {"a": 1, "b": 2}
    d["c"] = 2.5
    d["a"] += 0.5
    return d

print(prices())
