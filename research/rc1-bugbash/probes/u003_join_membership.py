def f():
    xs = [1, 2]
    xs.append(3.0)
    print(1 in xs, 1.0 in xs, 3 in xs, 3.5 in xs, xs.index(3), xs.count(2.0))

f()
