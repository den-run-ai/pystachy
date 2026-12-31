def f():
    xs = [10, 20]
    xs.append(0.5)
    a = xs[0] + xs[1]
    b = xs[0] * xs[2]
    print(a, type(a).__name__, b, type(b).__name__, xs[0] // xs[1], xs[1] % 7)

f()
