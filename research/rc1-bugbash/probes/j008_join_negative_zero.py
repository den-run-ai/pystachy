def f():
    xs = [0, 1]
    xs.append(-0.0)
    print(xs, [str(x) for x in xs], xs.count(0), -0.0 in xs, sorted(xs))

f()
