def f():
    xs = [1, 2]
    xs.append(2.0)
    d = {1: "one", 2: "two"}
    print([d[x] for x in xs], [d.get(x, "?") for x in xs])

f()
