import asyncio

async def walk(n: int):
    if n <= 0:
        return
    yield n
    async for v in walk(n - 1):
        yield v * 10

async def main() -> None:
    print([v async for v in walk(3)])

asyncio.run(main())
