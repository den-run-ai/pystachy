def f():
    xs = [7, -7]
    xs.append(7.5)
    for x in xs:
        print(x // 2, x % 2, -x // 2, divmod(x, 3))

f()
