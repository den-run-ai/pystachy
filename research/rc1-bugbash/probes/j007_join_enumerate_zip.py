def f():
    xs = [1, 2]
    xs.append(3.5)
    for i, x in enumerate(xs):
        print(i, x, i * x)
    print(list(zip(xs, "abc")))

f()
