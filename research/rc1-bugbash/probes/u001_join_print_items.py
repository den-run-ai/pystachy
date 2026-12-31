def f():
    xs = [1, 2]
    xs.append(2.5)
    print(xs, [type(x).__name__ for x in xs])
    xs[0] += 0.5
    print(xs, xs[1] // 2, xs[0] // 2)

f()
