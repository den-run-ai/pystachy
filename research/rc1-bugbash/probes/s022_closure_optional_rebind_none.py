def outer():
    x: int | None = 5
    def gen():
        if x is not None:
            yield 1
            yield x + 1
    g = gen()
    next(g)
    x = None
    try:
        print(next(g))
    except TypeError as e:
        print("TypeError")

outer()
