def f():
    total = 0
    for x in [1, 2.5, 3]:
        total += x
    print(total, type(total).__name__)
    n = 1
    n = n / 2
    print(n)

f()
