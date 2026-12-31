def build(n):
    acc = None
    acc = []
    for i in range(n):
        acc.append(i * i)
    return acc

print(build(4))
