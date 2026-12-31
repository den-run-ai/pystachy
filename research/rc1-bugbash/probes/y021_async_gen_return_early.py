import asyncio

async def upto(n: int, stop: int):
    for i in range(n):
        if i == stop:
            return
        yield i

async def main() -> None:
    print([x async for x in upto(10, 3)], [x async for x in upto(2, 5)])

asyncio.run(main())
