# pystachy: python-int
# A coroutine's int | None result keeps a promoting int past 64 bits, unannotated or annotated,
# as a def's does (#2306's review); so does an annotated generator's, which yield from and
# StopIteration take. A small one through a task stays as it was.
import asyncio
from typing import Generator


async def maybe(n: int):
    if n > 0:
        return n * 10**20
    return None


async def annotated(n: int) -> int | None:
    if n < 0:
        return None
    return n * 10**20


async def through(n: int):
    r = await annotated(n)
    return r


async def small(n: int) -> int | None:
    return n * 3 if n else None


def gen(n: int) -> Generator[int, None, int | None]:
    yield 1
    if n > 0:
        return n * 10**20
    return None


def outer(n: int) -> Generator[int, None, None]:
    r = yield from gen(n)
    print("yield from", r)


async def main() -> None:
    print(await maybe(2), await maybe(0))
    print(await annotated(3), await annotated(-1))
    v = await through(4)
    if v is not None:
        print(v + 1, v // 10**20)
    t = asyncio.create_task(small(5))
    print(await t, t.result(), await small(0))


asyncio.run(main())
print(list(outer(2)), list(outer(0)))
c = annotated(7)
try:
    c.send(None)
except StopIteration as e:
    print("StopIteration", e.value)
