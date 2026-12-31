def f():
    xs = [1, 2, 3]
    xs.insert(0, 0.5)
    print(xs, xs[1:], xs[::-1])

f()
