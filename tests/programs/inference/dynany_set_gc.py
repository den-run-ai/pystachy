# pystachy: dynamic-any
# A set or frozenset that only an Any value holds stays alive, with its elements, while the
# program allocates (#775): the box's payload and the set's table of boxes are scanned, and so are
# a set iterator's set and the frozenset keys of an Any dict. Under PYSTACHY_GC_STRESS_PROGRAM=1
# every allocation collects, so a missing root shows as a lost or reused element here.
from typing import Any


def make(n: int) -> Any:
    return {str(i * 7919) + "x" for i in range(n)}


def frozen(n: int) -> Any:
    return frozenset([(i, str(i)) for i in range(n)])


def churn(n: int) -> int:
    junk: list[list[int]] = []
    for i in range(n):
        junk.append([i, i + 1, i + 2])
    return len(junk)


held: Any = make(40)
fz: Any = frozen(30)
keyed: Any = {frozenset({str(9) + "k"}): [1, 2]}
churn(300)
total = 0
for v in held:
    churn(5)
    total += len(v)
print(len(held), total, "0x" in held, str(39 * 7919) + "x" in held)
it: Any = iter(fz)
seen = 0
for _ in range(10):
    churn(20)
    seen += next(it)[0] >= 0
print(seen, len(fz), (29, "29") in fz, (30, "30") in fz)
churn(200)
print(keyed[frozenset({"9k"})], len(keyed))
grown: Any = set()
for i in range(60):
    grown.add(str(i) + "g")
    churn(3)
grown |= make(10)
grown -= {"0g"}
print(len(grown), "59g" in grown, "0g" in grown, sorted(grown)[:3])
nested: Any = [{"a" + str(i)} for i in range(20)]
churn(200)
print(sum(len(x) for x in nested), sorted(nested[19]))
