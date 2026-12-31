def f():
    xs = [7, 8]
    xs.append(7.456)
    print([round(x, 1) for x in xs], [round(x) for x in xs], [int(x) for x in xs], [float(x) for x in xs])

f()
