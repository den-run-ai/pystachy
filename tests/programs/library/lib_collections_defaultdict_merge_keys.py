# A defaultdict of a base class's keys takes a dict of a subclass's keys: update(), |= and |
# (key by key, as the dict's type is not the defaultdict's)
from collections import defaultdict


class Base:
    def __init__(self, n: int) -> None:
        self.n = n

    def __hash__(self) -> int:
        return self.n

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Base) and other.n == self.n


class Derived(Base):
    pass


def base_keys() -> None:
    d: dict[Derived, int] = {Derived(1): 1}
    dd: defaultdict[Base, int] = defaultdict(int)
    dd.update(d)
    dd |= d
    print(sorted(k.n for k in dd), dd[Base(1)], dd[Base(2)], len(dd | d))


base_keys()
