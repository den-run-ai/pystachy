# A defaultdict of a base class's objects takes a dict of a subclass's: update(), |= and both
# sides of | (key by key, as the dict's type is not the defaultdict's)
from collections import defaultdict


class Base:
    def __init__(self, n: int) -> None:
        self.n = n


class Derived(Base):
    pass


def base_values() -> None:
    d: dict[str, Derived] = {"a": Derived(1)}
    dd: defaultdict[str, Base] = defaultdict(lambda: Base(0))
    dd.update(d)
    dd |= d
    e = dd | d
    f = d | dd
    print(sorted((k, v.n) for k, v in dd.items()), len(e), len(f), dd["z"].n)
    print(type(dd["a"]).__name__, type(e["a"]).__name__, type(f["z"]).__name__)


base_values()
