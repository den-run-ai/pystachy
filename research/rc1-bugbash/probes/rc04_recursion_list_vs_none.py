def path(n):
    if n > 0:
        rest = path(n - 1)
        return [n] + rest
    return []

print(path(3), path(0))
