# x in a class body's Iterable field that holds one of collections' containers (#2178): the
# container's answer, for an x of the items' type and of another; a Counter or defaultdict
# looks x up by its hash, where a deque asks each item.
from collections import Counter, OrderedDict, defaultdict, deque
from typing import Iterable


class Key:
    loud = False

    def __init__(self, n: int) -> None:
        self.n = n

    def __eq__(self, other: object) -> bool:
        if Key.loud:
            print("Key.__eq__", self.n)
        return isinstance(other, Key) and other.n == self.n

    def __hash__(self) -> int:
        if Key.loud:
            print("Key.__hash__", self.n)
        return self.n % 2


class Box:
    xs: Iterable[int]

    def __init__(self, xs: Iterable[int]) -> None:
        self.xs = xs


class Keys:
    keys: Iterable[Key]

    def __init__(self, keys: Iterable[Key]) -> None:
        self.keys = keys


ordered: OrderedDict[int, str] = OrderedDict()
ordered[1] = "a"
ordered[2] = "b"
counts: defaultdict[int, int] = defaultdict(int)
counts[1] += 1
counts[2] += 1
boxes = [Box(deque([1, 2])), Box(ordered), Box(Counter([1, 2, 2])), Box(counts)]
for box in boxes:
    print(2 in box.xs, 7 in box.xs, 7 not in box.xs, "a" in box.xs, 2.0 in box.xs, None in box.xs, True in box.xs)
print(len(counts), sorted(counts))
k1 = Key(1)
k2 = Key(2)
tally: defaultdict[Key, int] = defaultdict(int)
tally[k1] += 1
tally[k2] += 1
held = [Keys(Counter([k1, k2])), Keys(tally), Keys(deque([k1, k2]))]
Key.loud = True
for keys in held:
    print(k2 in keys.keys)
    print(Key(3) in keys.keys)
    print(Key(4) not in keys.keys)
Key.loud = False
print(len(tally))
