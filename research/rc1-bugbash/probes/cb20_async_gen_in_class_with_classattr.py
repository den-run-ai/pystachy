import asyncio

class Ticker:
    step = 2
    async def ticks(self, n: int):
        for i in range(n):
            await asyncio.sleep(0)
            yield i * self.step

async def main() -> None:
    t = Ticker()
    a = [x async for x in t.ticks(3)]
    Ticker.step = 5
    b = [x async for x in t.ticks(3)]
    print(a, b)

asyncio.run(main())
