def f():
    xs = [5, 3]
    xs.append(4.5)
    xs.sort()
    print(xs, xs.index(4.5), xs.index(5))
    xs.remove(3)
    print(xs, xs * 2, xs + [1], list(reversed(xs)), xs[1:])

f()
