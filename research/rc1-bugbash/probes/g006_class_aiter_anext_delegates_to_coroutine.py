import asyncio

class Pages:
    def __init__(self, n: int) -> None:
        self.i = 0
        self.n = n
    def __aiter__(self) -> "Pages":
        return self
    async def fetch(self) -> str:
        await asyncio.sleep(0)
        if self.i >= self.n:
            raise StopAsyncIteration
        self.i += 1
        return f"page{self.i}"
    async def __anext__(self) -> str:
        return await self.fetch()

async def main() -> None:
    print([p async for p in Pages(3)])

asyncio.run(main())
