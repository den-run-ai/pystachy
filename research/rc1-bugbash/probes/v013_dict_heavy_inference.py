def build(n):
    d = {}
    for i in range(n):
        k = i % 97
        if k not in d:
            d[k] = []
        d[k].append(i)
    return sum(len(v) for v in d.values()), len(d), d[5][:3]

print(build(50000))
