# A defaultdict subclass's __setitem__ does not run for the items that update() and |= take from
# a dict or a defaultdict of its types, as CPython's dict_merge stores them itself
from collections import defaultdict

seen: list[str] = []


class Logged(defaultdict[str, int]):
    def __setitem__(self, key: str, value: int) -> None:
        seen.append(key)
        super().__setitem__(key, value)


def run() -> None:
    d: dict[str, int] = {"a": 1}
    x = Logged(int)
    x.update(d)
    x |= d
    other: defaultdict[str, int] = defaultdict(int, d)
    x.update(other)
    x["b"] = 2
    print(sorted(x.items()), seen)


run()
