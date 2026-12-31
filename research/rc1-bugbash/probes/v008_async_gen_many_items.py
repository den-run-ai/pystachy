import asyncio

async def gen(n: int):
    for i in range(n):
        if i % 1000 == 0:
            await asyncio.sleep(0)
        yield i

async def main() -> None:
    t = 0
    async for v in gen(200000):
        t += v
    print(t)

asyncio.run(main())
