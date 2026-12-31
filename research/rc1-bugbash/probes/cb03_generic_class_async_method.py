import asyncio
from typing import Generic, TypeVar

T = TypeVar("T")

class Box(Generic[T]):
    def __init__(self, v: T) -> None:
        self.v = v
    async def get(self) -> T:
        await asyncio.sleep(0)
        return self.v

async def main() -> None:
    print(await Box(3).get() + 1, (await Box("a").get()).upper())

asyncio.run(main())
