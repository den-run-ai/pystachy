def f():
    y: int | None = 3
    if y is not None:
        g = (y * i for i in range(3))
        y = 10
        print(list(g))

f()
