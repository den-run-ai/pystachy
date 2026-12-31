def f():
    xs = [1, 2]
    xs += [2.5]
    return [x * 2 for x in xs]

print(f())
