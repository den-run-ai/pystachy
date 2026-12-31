def collect(n, acc=None):
    if acc is None:
        acc = []
    if n == 0:
        return acc
    acc.append(n)
    return collect(n - 1, acc)

print(collect(4), collect(0))
