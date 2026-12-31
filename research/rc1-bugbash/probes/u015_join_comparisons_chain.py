def f():
    xs = [1, 5]
    xs.append(2.5)
    print([1 < x < 3 for x in xs], [x == 2.5 for x in xs], xs > [1, 5])

f()
