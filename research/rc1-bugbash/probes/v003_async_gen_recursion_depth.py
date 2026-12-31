import asyncio

async def nest(n: int):
    if n == 0:
        yield 0
        return
    async for v in nest(n - 1):
        yield v + 1

async def main() -> None:
    print([v async for v in nest(150)])

asyncio.run(main())
