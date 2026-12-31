def split(n):
    if n >= 10:
        q, r = split(n // 10)
        return q + 1, r + n % 10
    return 1, n

print(split(9), split(12345))
