def f():
    xs = [1, 2]
    xs.append(2.0)
    print([str(x) for x in xs], [repr(x) for x in xs], [f"{x}" for x in xs], [f"{x:>5}" for x in xs])
    print(" ".join(map(str, xs)))

f()
