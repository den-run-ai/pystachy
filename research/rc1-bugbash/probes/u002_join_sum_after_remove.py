def f():
    xs = [1, 2]
    xs.append(0.5)
    print(sum(xs))
    xs.pop()
    s = sum(xs)
    print(s, type(s).__name__)

f()
