def f():
    xs = [1, 2]
    xs.append(1.0)
    print(xs[0] == xs[2], hash(xs[0]) == hash(xs[2]), xs[0] is xs[2])

f()
