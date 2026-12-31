def f():
    xs = [1, 2]
    xs.append(1.5)
    for x in xs:
        try:
            print(x // 0)
        except ZeroDivisionError as e:
            print("ZDE", e)

f()
