# Async generators that iterate each other three deep, and asynchronous comprehensions inside an
# async for and inside each other.
import asyncio


async def base(n: int):
    for i in range(n):
        await asyncio.sleep(0)
        yield i


async def doubled(n: int):
    async for x in base(n):
        yield x * 2


async def plus_one(n: int):
    async for x in doubled(n):
        await asyncio.sleep(0)
        yield x + 1


async def main() -> None:
    async for x in plus_one(3):
        print("three deep", x)
    async for row in base(3):
        print(row, [y async for y in doubled(row + 1)])
    print([[z async for z in base(k)] async for k in base(3)])


asyncio.run(main())
