import asyncio

async def evens(n: int):
    for i in range(n):
        if i % 2 == 0:
            await asyncio.sleep(0)
            yield i

async def main() -> None:
    total = 0
    async for v in evens(10):
        total += v
    print(total)
    print([v async for v in evens(7)])

asyncio.run(main())
