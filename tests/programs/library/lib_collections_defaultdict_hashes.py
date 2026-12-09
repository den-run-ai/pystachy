# A defaultdict copies and merges a dict's items, or another defaultdict's, with the hashes that
# they store, as CPython's dict_merge does: no key's __hash__ runs again, so one that counts its
# calls counts none, and one that raises after the key went in raises nowhere (#2002)
from collections import defaultdict

calls: list[int] = [0]
broken: list[bool] = [False]


class Key:
    def __init__(self, n: int) -> None:
        self.n = n

    def __hash__(self) -> int:
        if broken[0]:
            raise RuntimeError("hashed again")
        calls[0] += 1
        return self.n

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Key) and other.n == self.n

    def __repr__(self) -> str:
        return f"Key({self.n})"


def report(label: str, before: int, result: defaultdict[Key, int]) -> None:
    print(label, calls[0] - before, sorted((k.n, v) for k, v in result.items()))


d: dict[Key, int] = {Key(1): 1, Key(2): 2}
e: dict[Key, int] = {Key(3): 3}
b = calls[0]
dd: defaultdict[Key, int] = defaultdict(int, d)
report("constructor", b, dd)
b = calls[0]
report("copy()", b, dd.copy())
b = calls[0]
report("dd | dict", b, dd | e)
b = calls[0]
report("dict | dd", b, e | dd)
b = calls[0]
report("dd | dd", b, dd | dd)
other: defaultdict[Key, int] = defaultdict(int)
b = calls[0]
other.update(dd)
report("update(dd)", b, other)
b = calls[0]
other |= e
report("|= dict", b, other)

broken[0] = True
for label in ("constructor", "copy()", "dd | dict", "dict | dd", "dd | dd", "update(dict)", "|= dd"):
    try:
        if label == "constructor":
            r = defaultdict(int, d)
        elif label == "copy()":
            r = dd.copy()
        elif label == "dd | dict":
            r = dd | e
        elif label == "dict | dd":
            r = e | dd
        elif label == "dd | dd":
            r = dd | dd
        elif label == "update(dict)":
            r = defaultdict(int)
            r.update(d)
        else:
            r = defaultdict(int)
            r |= dd
        print(label, sorted((k.n, v) for k, v in r.items()))
    except RuntimeError as err:
        print(label, "RuntimeError:", err)
