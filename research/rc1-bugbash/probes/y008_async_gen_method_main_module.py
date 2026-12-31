import asyncio

class Feed:
    def __init__(self, items: list[str]) -> None:
        self.items = items
    async def stream(self):
        for it in self.items:
            await asyncio.sleep(0)
            yield it.upper()

async def main() -> None:
    f = Feed(["a", "b"])
    print([x async for x in f.stream()])

asyncio.run(main())
