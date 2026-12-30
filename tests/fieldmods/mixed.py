# a class whose field's first store has no single type, beside one whose store has
# (tests/programs/imports/field_import_unused_mixed.py, tests/errors/inference/field_import_mixed_store.py,
# tests/errors/inference/field_import_dispatch_mixed.py)


def pick(c: bool, a: int, s: str):
    return a if c else [s]  # (an int and a list, which no inferred union holds)


class Pick:
    def __init__(self, k: int) -> None:
        self.v = pick(k > 0, k, "x")


class Fine:
    def __init__(self, k: int) -> None:
        self.v = k * 2


class Base:
    def m(self) -> int:
        return 1


class Sub(Base):
    def __init__(self, k: int) -> None:
        self.v = pick(k > 0, k, "x")

    def m(self) -> int:
        return 2 if self.v else 3
