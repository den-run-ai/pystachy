def f():
    xs = [2**53 + 1, 1]
    xs.append(0.5)
    print(xs[0], xs[0] + 1, xs[0] == 2**53 + 1, float(xs[0]))

f()
