def f():
    xs = [1, 2]
    xs.append(1.5)
    counts = {}
    for x in xs:
        counts[x] = counts.get(x, 0) + 1
    print(counts)

f()
