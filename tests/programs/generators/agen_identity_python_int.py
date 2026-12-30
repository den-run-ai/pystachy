# pystachy: dynamic-any
# pystachy: python-int
# A promoting int past 64 bits that an async generator yields keeps its value and its object, as
# agen_identity.py's ints do.
import asyncio
from typing import Any


async def ints(x: int):
    await asyncio.sleep(0)
    yield x
    await asyncio.sleep(0)
    yield x


async def floats(f: float):
    yield f


async def relayed(x: int):
    async for v in ints(x):
        yield v


async def main() -> None:
    x = int("1" + "0" * 30)
    a: Any = x
    async for v in ints(x):
        b: Any = v
        print("int", b is a, b)
    f = float("2.5")
    fa: Any = f
    async for w in floats(f):
        fb: Any = w
        print("float", fb is fa)
    async for r in relayed(x):
        rb: Any = r
        print("relayed", rb is a)
    print("comprehension", [c is a for c in [y async for y in ints(x)]])


asyncio.run(main())
