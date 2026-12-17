import tomllib

def swap_all(xs: list[int]) -> list[int]:
    i, j = 0, len(xs) - 1
    while i < j:
        xs[i], xs[j] = xs[j], xs[i]
        i, j = i + 1, j - 1
    return xs
def gcd(a: int, b: int) -> int:
    while b:
        a, b = b, a % b
    return a
def minmax(xs: list[float]) -> tuple[float, float]:
    lo, hi = xs[0], xs[0]
    for x in xs:
        lo, hi = min(lo, x), max(hi, x)
    return lo, hi
x, y = 1.5, 2
y, x = x, y
print(swap_all([1, 2, 3, 4, 5]), gcd(48, 18), minmax([3.0, -1.0, 2.0]), x, y, str([x, y]))
