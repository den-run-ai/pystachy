def pick(i):
    return i if i % 2 else float(i)

d = {}
for i in range(4):
    d[pick(i)] = i
print(d, d.get(2), d.get(2.0))
