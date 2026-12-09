# A defaultdict of Base | Derived keys takes a dict of its own type (with the hashes that it
# stores) and a dict of Derived keys (key by key): update(), |= and |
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


def union_object_keys() -> None:
    same: dict[Base | Derived, int] = {Derived(1): 1}
    narrower: dict[Derived, int] = {Derived(2): 2}
    dd: defaultdict[Base | Derived, int] = defaultdict(int)
    dd.update(same)
    dd.update(narrower)
    dd |= narrower
    print(sorted(k.n for k in dd), dd[Base(3)], len(dd | narrower), len(narrower | dd))


union_object_keys()
