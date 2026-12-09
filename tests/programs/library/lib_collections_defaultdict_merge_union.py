# A defaultdict of int | str values takes a dict, and a defaultdict, of int values: update(),
# |= and | (key by key, each value stored as the union's)
from collections import defaultdict


def union_values() -> None:
    d: dict[str, int] = {"a": 1}
    dd: defaultdict[str, int | str] = defaultdict(str)
    dd["b"] = "x"
    dd.update(d)
    dd |= d
    other: defaultdict[str, int] = defaultdict(int, d)
    dd.update(other)
    dd |= other
    print(sorted((k, str(v)) for k, v in (dd | d).items()), repr(dd["m"]))
    print(sorted((k, type(v).__name__) for k, v in (dd | other).items()))


union_values()
