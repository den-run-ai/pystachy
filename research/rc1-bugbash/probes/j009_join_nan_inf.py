def f():
    xs = [1, 2]
    xs.append(float("inf"))
    xs.append(float("nan"))
    print(xs, max(xs[:3]), [x > 1 for x in xs])

f()
