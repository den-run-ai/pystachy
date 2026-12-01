"""list.sort() and sorted(), whose timsort moved to runtime.py. Inputs are built before timing;
each iteration sorts a fresh copy."""
import sys
from time import perf_counter


class Item:
    def __init__(self, key: int) -> None:
        self.key = key

    def __lt__(self, other: "Item") -> bool:
        return self.key < other.key


def rand(state: list[int], n: int) -> int:
    state[0] = (state[0] * 1103515245 + 12345) % 2147483648
    return state[0] // 65536 % n


def ints(n: int, xs: list[int]) -> int:
    # 1,000 random ints: binary insertion and the merges by selects
    total = 0
    for i in range(n):
        ys = xs[:]
        ys.sort()
        total += ys[i & 511]
    return total


def floats(n: int, xs: list[float]) -> float:
    # 1,000 random floats
    total = 0.0
    for i in range(n):
        ys = xs[:]
        ys.sort()
        total += ys[i & 511]
    return total


def strs(n: int, xs: list[str]) -> int:
    # 1,000 strs: the merges by branches
    total = 0
    for i in range(n):
        total += len(sorted(xs)[i & 511])
    return total


def objects(n: int, xs: list[Item]) -> int:
    # 300 objects with __lt__
    total = 0
    for i in range(n):
        total += sorted(xs)[i & 255].key
    return total


def keyed(n: int, xs: list[str]) -> int:
    # sorted(xs, key=len) of 1,000 strs: records of the keys and the items
    total = 0
    for i in range(n):
        total += len(sorted(xs, key=len)[i & 511])
    return total


def runs(n: int, xs: list[int]) -> int:
    # 4,000 ints in long ascending runs: count_run, powersort and galloping merges
    total = 0
    for i in range(n):
        ys = xs[:]
        ys.sort()
        total += ys[i & 2047]
    return total


kind = sys.argv[1]
n = int(sys.argv[2])
state = [12345]
int_items = [rand(state, 1000000) for _ in range(1000)]
float_items = [rand(state, 1000000) / 7.0 for _ in range(1000)]
str_items = ["k" + str(rand(state, 100000)) for _ in range(1000)]
objs = [Item(rand(state, 1000)) for _ in range(300)]
run_items: list[int] = []
for r in range(8):
    base = rand(state, 1000)
    for j in range(500):
        run_items.append(base + j * 3 + r)
start = perf_counter()
if kind == "sort-ints":
    result = ints(n, int_items)
elif kind == "sort-floats":
    result = int(floats(n, float_items))
elif kind == "sort-strs":
    result = strs(n, str_items)
elif kind == "sort-objects":
    result = objects(n, objs)
elif kind == "sort-key":
    result = keyed(n, str_items)
elif kind == "sort-runs":
    result = runs(n, run_items)
else:
    raise ValueError("unknown workload")
elapsed = perf_counter() - start
print(result, elapsed)
