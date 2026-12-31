def f():
    xs = [1, 2]
    xs.append(1.0)
    xs.append(2.5)
    print(len(set(xs)), sorted(set(xs)))

f()
