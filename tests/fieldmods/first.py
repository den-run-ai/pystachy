# classes whose fields only the store the program compiles first types
# (tests/programs/imports/field_import_first_store.py)
from typing import Sequence


def label_of(n, *, prefix="#"):
    return prefix + str(n)


class Kinds:
    def __init__(self, args: Sequence[int] | None, kinds: list[int]) -> None:
        if not args:
            args = []
        self.args = tuple(args)
        self.min_args = kinds.count(0)
        self.items = []

    def add(self, x: int) -> None:
        self.items.append(x)


class Holder:
    def __init__(self, n: int) -> None:
        self.label = label_of(n, prefix="n")
        self.pairs = {}
        self.pairs[n] = self.label


class Late:
    def __init__(self, n: int) -> None:
        self.n = n

    def start(self) -> None:
        self.seen = {self.n: str(self.n)}
