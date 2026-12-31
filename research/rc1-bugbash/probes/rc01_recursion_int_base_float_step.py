def h(n):
    if n > 0:
        return h(n - 1) / 2
    return 1

print(h(0), h(1), h(3))
