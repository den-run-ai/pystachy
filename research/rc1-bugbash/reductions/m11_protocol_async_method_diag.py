import asyncio
from typing import Protocol

class Source(Protocol):
    async def read(self) -> str: ...

class A:
    async def read(self) -> str:
        return "a"

async def collect(srcs: list[Source]) -> str:
    return "".join([await s.read() for s in srcs])

print(asyncio.run(collect([A()])))
