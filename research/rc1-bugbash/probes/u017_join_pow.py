def f():
    xs = [2, 3]
    xs.append(0.5)
    print([x ** 2 for x in xs], [2 ** x for x in xs])

f()
