# A defaultdict made of a dict of its own type shares the dict's values, as CPython's does,
# and so does one that takes another defaultdict's
from collections import defaultdict


def list_values() -> None:
    xs = [1]
    d: dict[str, list[int]] = {"k": xs}
    dd: defaultdict[str, list[int]] = defaultdict(list, d)
    dd["k"].append(2)
    print(xs, dd["new"])
    again: defaultdict[str, list[int]] = defaultdict(list)
    again.update(dd)
    again["k"].append(3)
    merged = again | dd
    merged["k"].append(4)
    print(xs, dd["k"] is again["k"], merged["k"] is xs, sorted(merged))


list_values()
