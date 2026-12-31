def k(n):
    if n > 0:
        return str(k(n - 1)) + "!"
    return 0

print(k(0), k(2))
