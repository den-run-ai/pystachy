# A Protocol whose method is async: a value of the protocol's type runs its object's coroutine
# method, which await takes (#2298).
import asyncio
from typing import Protocol


class Source(Protocol):
    def name(self) -> str: ...

    async def read(self, n: int) -> str: ...


class Plain:
    def name(self) -> str:
        return "plain"

    async def read(self, n: int) -> str:
        return "p" * n


class Slow:
    def name(self) -> str:
        return "slow"

    async def read(self, n: int) -> str:
        await asyncio.sleep(0)
        return "s" * n


async def use(s: Source) -> str:
    return s.name() + ":" + await s.read(2)


async def main() -> None:
    sources: list[Source] = [Plain(), Slow()]
    for s in sources:
        print(await use(s))


asyncio.run(main())
