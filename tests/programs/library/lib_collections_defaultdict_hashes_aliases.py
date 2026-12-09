# A defaultdict of int | None values takes the items of a dict of Optional[int], Union[int, None],
# None | int and aliased values with the hashes that it stores, as these spell its own type: no
# key's __hash__ runs again
from collections import defaultdict
from typing import Optional, Union, TypeAlias

calls: list[int] = [0]


class Key:
    def __init__(self, n: int) -> None:
        self.n = n

    def __hash__(self) -> int:
        calls[0] += 1
        return self.n

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Key) and other.n == self.n


OptInt = Optional[int]
OptInt2: TypeAlias = "int | None"


def check(name: str, dd: defaultdict[Key, int | None], before: int) -> None:
    print(name, len(dd), calls[0] - before)


def run() -> None:
    a: dict[Key, Optional[int]] = {Key(1): 1, Key(2): None}
    b: dict[Key, Union[int, None]] = {Key(1): 1}
    c: dict[Key, OptInt] = {Key(1): 1}
    e: dict[Key, OptInt2] = {Key(1): 1}
    f: dict[Key, None | int] = {Key(1): 1}
    dd: defaultdict[Key, int | None] = defaultdict(lambda: None)
    n = calls[0]
    dd.update(a)
    check("Optional[int]", dd, n)
    n = calls[0]
    dd.update(b)
    check("Union[int, None]", dd, n)
    n = calls[0]
    dd.update(c)
    check("alias", dd, n)
    n = calls[0]
    dd.update(e)
    check("TypeAlias", dd, n)
    n = calls[0]
    dd.update(f)
    check("None | int", dd, n)


run()
