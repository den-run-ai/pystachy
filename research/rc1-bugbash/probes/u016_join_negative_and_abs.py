def f():
    xs = [-3, 4]
    xs.append(-0.5)
    print([abs(x) for x in xs], [-x for x in xs], [round(x) for x in xs], [int(x) for x in xs])

f()
