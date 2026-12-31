def f():
    vals = [1, 2, 3]
    k = 2
    g = (v * k for v in vals)
    k = 5
    print(list(g))
    if (m := 3) > 2:
        h = (v + m for v in vals)
        m = 100
        print(list(h))

f()
