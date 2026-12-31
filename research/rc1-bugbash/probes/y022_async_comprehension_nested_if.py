import asyncio

async def gen(n: int):
    for i in range(n):
        await asyncio.sleep(0)
        yield i

async def main() -> None:
    print([(i, j) async for i in gen(3) for j in range(i) if (i + j) % 2])
    print({i: [j async for j in gen(i)] async for i in gen(3)})

asyncio.run(main())
