# A defaultdict of Optional[Base] keys takes a dict of its own type (with the hashes that it
# stores) and a dict of Base keys (key by key): update(), |= and |
from collections import defaultdict
from typing import Optional


class Base:
    def __init__(self, n: int) -> None:
        self.n = n

    def __hash__(self) -> int:
        return self.n

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Base) and other.n == self.n


class Derived(Base):
    pass


def optional_object_keys() -> None:
    same: dict[Optional[Base], int] = {None: 0, Base(1): 1}
    narrower: dict[Base, int] = {Base(2): 2}
    dd: defaultdict[Optional[Base], int] = defaultdict(int)
    dd.update(same)
    dd.update(narrower)
    dd |= narrower
    print(sorted((-1 if k is None else k.n, v) for k, v in dd.items()), dd[None], len(dd | narrower), len(same | dd))


optional_object_keys()
