# The rewrites that the errors for these shapes name, applied: each compiles and prints what
# CPython prints (tests/errors/containers/items_union_*.py, field_empty_list_mixed.py for Bag,
# recursion_*.py, and closure_empty_capture.py for reach(), whose dfs() needs no annotation).
result: list[int | float] = []
result.append(1)
result.append(2.5)

totals: dict[str, int | float] = {}
for k, v in [("a", 1.5), ("b", 2.0)]:
    totals[k] = totals.get(k, 0) + v


class Acc:
    def __init__(self):
        self.vals: list[int | float] = [1, 2]

    def add(self, v):
        self.vals.append(v)


class Bag:
    def __init__(self) -> None:
        self.xs: list[int | str] = []


def find(xs, x, i) -> int | None:
    if i < len(xs) and xs[i] != x:
        return find(xs, x, i + 1)
    if i == len(xs):
        return None
    return i


def f(n) -> str | int:
    if n > 5:
        return f(n - 1)
    if n > 2:
        return "big"
    return 0


def reach(graph, start):
    visited: set[int] = set()

    def dfs(n) -> None:
        if n in visited:
            return
        visited.add(n)
        for m in graph[n]:
            dfs(m)

    dfs(start)
    return sorted(visited)


a = Acc()
a.add(2.5)
print(result, totals, a.vals, find([1, 2, 3], 3, 0), find([1], 5, 0), f(1), f(7))
print(reach({1: [2], 2: []}, 1))
b = Bag()
b.xs.append(1)
b.xs.append("a")
print(b.xs)
