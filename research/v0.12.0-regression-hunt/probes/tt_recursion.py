import tomllib

def ack(m: int, n: int) -> int:
    if m == 0:
        return n + 1
    if n == 0:
        return ack(m - 1, 1)
    return ack(m - 1, ack(m, n - 1))
def depth(xs: list[object]) -> int:
    best = 0
    for x in xs:
        if isinstance(x, list):
            best = max(best, depth(x))
    return best + 1
print(ack(2, 3), depth([1, [2, [3]], []]), str([1, [2]]))
