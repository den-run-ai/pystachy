def depth(n):
    if n > 0:
        return depth(n - 1) + 1
    return 0

def collatz(n):
    if n != 1:
        return 1 + collatz(n // 2 if n % 2 == 0 else 3 * n + 1)
    return 0

print(depth(5), collatz(27))
