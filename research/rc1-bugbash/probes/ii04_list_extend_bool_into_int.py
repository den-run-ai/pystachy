def f():
    xs = []
    xs.append(1)
    xs.extend([True, False])
    print(xs, sum(xs))

f()
