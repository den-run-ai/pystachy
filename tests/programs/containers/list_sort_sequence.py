# list.sort() makes CPython's exact sequence of comparisons: a checksum of each pair that __lt__
# sees, for sizes around minrun, natural runs, descending stretches with equal items, galloping
# data, NaNs among floats, strs, key= and reverse=; a comparison that allocates keeps the items
# that are only in the merge buffer; a comparison that raises leaves every item in the list, and
# a list that grows during its sort fails afterwards
class Item:
    def __init__(self, key: int, tag: int) -> None:
        self.key = key
        self.tag = tag

    def __lt__(self, other: "Item") -> bool:
        LOG[0] += 1
        LOG[1] = (LOG[1] * 31 + self.tag * 7 + other.tag) % 1000000007
        return self.key < other.key


class Churn:
    # __lt__ allocates, so the collector runs while items are only in the merge buffer
    def __init__(self, key: int) -> None:
        self.key = key
        self.payload = [key, key * 2, key * 3]

    def __lt__(self, other: "Churn") -> bool:
        return int(str(self.key) + "0") < int(str(other.key) + "0")


class Raiser:
    def __init__(self, key: int) -> None:
        self.key = key

    def __lt__(self, other: "Raiser") -> bool:
        LOG[0] += 1
        if LOG[0] == LIMIT[0]:
            raise ValueError("stop at " + str(LOG[0]))
        return self.key < other.key


class Grower:
    def __init__(self, key: int, home: list["Grower"]) -> None:
        self.key = key
        self.home = home

    def __lt__(self, other: "Grower") -> bool:
        if len(self.home) == 0:
            self.home.append(Grower(-1, []))
        return self.key < other.key


LOG = [0, 0]
LIMIT = [0]


def rand(state: list[int], n: int) -> int:
    state[0] = (state[0] * 1103515245 + 12345) % 2147483648
    return state[0] // 65536 % n


def shape(state: list[int], n: int, kind: int) -> list[int]:
    # 0 random, 1 few values, 2 ascending runs, 3 descending runs with equal stretches,
    # 4 two interleaved sorted halves (galloping), 5 sorted but for a few swaps
    out: list[int] = []
    for i in range(n):
        if kind == 0:
            out.append(rand(state, 1000))
        elif kind == 1:
            out.append(rand(state, 4))
        elif kind == 2:
            out.append(i % 37 + rand(state, 3))
        elif kind == 3:
            out.append(-(i // 3) + 50 * (i // 97))
        elif kind == 4:
            out.append(i if i < n // 2 else i - n // 2 + (i % 2) * 1000)
        else:
            out.append(i)
    if kind == 5:
        for _ in range(3):
            a = rand(state, n) if n > 0 else 0
            b = rand(state, n) if n > 0 else 0
            if n > 0:
                out[a], out[b] = out[b], out[a]
    return out


def items(keys: list[int]) -> list[Item]:
    return [Item(k, i) for i, k in enumerate(keys)]


state = [7]
for n in [0, 1, 2, 5, 31, 63, 64, 65, 127, 128, 200, 1000, 2500]:
    line: list[str] = []
    for kind in range(6):
        keys = shape(state, n, kind)
        LOG[0] = 0
        LOG[1] = 0
        xs = items(keys)
        xs.sort()
        first = [x.tag for x in xs[:3]]
        line.append(str(LOG[0]) + ":" + str(LOG[1]) + ":" + str(first))
        LOG[0] = 0
        LOG[1] = 0
        ys = sorted(items(keys), reverse=True)
        line.append(str(LOG[0]) + ":" + str(LOG[1]) + ":" + str([y.tag for y in ys[:2]]))
        ints = sorted(keys)
        line.append(str(ints == sorted(keys, key=lambda v: v)) + str(sum(ints[i] * (i + 1) for i in range(len(ints))) % 99991))
    print(n, " ".join(line))

nan = float("nan")
floats = [3.0, nan, 1.0, -0.0, 0.0, 2.5, nan, -1.0, float("inf"), 1.0, -float("inf")] * 9
print([repr(x) for x in sorted(floats)[:20]])
print([repr(x) for x in sorted(floats, reverse=True)[:20]])
words = ["w" + str(rand(state, 500)) + "x" * rand(state, 4) for _ in range(300)]
print(sorted(words)[:8], sorted(words, key=len)[:5], sorted(words, key=lambda w: w[::-1], reverse=True)[:5])

for limit in [1, 2, 10, 60, 200, 700]:
    raisers = [Raiser(k) for k in shape(state, 300, 0)]
    before = sorted([r.key for r in raisers])
    LOG[0] = 0
    LIMIT[0] = limit
    try:
        raisers.sort()
    except ValueError as error:
        print(limit, error, len(raisers), sorted([r.key for r in raisers]) == before)

churn = [Churn(k) for k in shape(state, 2500, 0)]
churn.sort()
print(all(churn[i].key <= churn[i + 1].key for i in range(len(churn) - 1)), sum(c.payload[2] - 3 * c.key for c in churn), len(churn))

growers: list[Grower] = []
for k in [3, 1, 2]:
    growers.append(Grower(k, growers))
try:
    growers.sort()
    print("sorted")
except ValueError as error:
    print(type(error).__name__, error, len(growers), [g.key for g in growers])
