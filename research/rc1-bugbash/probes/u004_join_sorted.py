def f():
    xs = [3, 1]
    xs.append(2.5)
    xs.append(1.0)
    print(sorted(xs), sorted(xs, reverse=True), min(xs), max(xs))

f()
