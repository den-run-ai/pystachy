def a(n):
    if n <= 0:
        return 1
    return b(n - 1) * 3

def b(n):
    if n <= 0:
        return 2
    return a(n - 1) + 1

print(a(0), a(3), b(4))
