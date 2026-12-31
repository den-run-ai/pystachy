import asyncio

async def inner(n: int):
    for i in range(n):
        yield i

async def outer(n: int):
    async for i in inner(n):
        async for j in inner(i):
            yield (i, j)

async def main() -> None:
    print([p async for p in outer(4)])

asyncio.run(main())
