# async with of a manager whose __aexit__ has parameters annotated object, as its sync twin's
# __exit__ may: a block that ends normally (None for each argument), and one that raises, whose
# exception __aexit__ suppresses or lets go on
from typing import Any


class M:
    def __init__(self, keep: bool) -> None:
        self.keep = keep

    async def __aenter__(self) -> "M":
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> bool:
        print("aexit", exc_type is None, exc is None)
        return self.keep


class S:
    def __init__(self, keep: bool) -> None:
        self.keep = keep

    def __enter__(self) -> "S":
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> bool:
        print("exit", exc_type is None, exc is None)
        return self.keep


async def ends(keep: bool) -> int:
    async with M(keep):
        return 1


async def raises(keep: bool) -> int:
    async with M(keep):
        raise ValueError("x")
    return 5


def sync_ends(keep: bool) -> int:
    with S(keep):
        return 2


def sync_raises(keep: bool) -> int:
    with S(keep):
        raise ValueError("y")
    return 6


for keep in (True, False):
    c = ends(keep)
    try:
        c.send(None)
    except StopIteration as e:
        print("returned", e.value)
    d = raises(keep)
    try:
        d.send(None)
    except StopIteration as e:
        print("returned", e.value)
    except ValueError as e:
        print("raised", e)
    print("sync returned", sync_ends(keep))
    try:
        print("sync returned", sync_raises(keep))
    except ValueError as e:
        print("sync raised", e)
