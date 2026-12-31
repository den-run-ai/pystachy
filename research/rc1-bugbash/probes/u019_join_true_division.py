def f():
    xs = [10, 4]
    xs.append(2.5)
    print([x / 4 for x in xs], [100 / x for x in xs])

f()
