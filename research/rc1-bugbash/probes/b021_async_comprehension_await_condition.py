import asyncio

async def nums(n: int):
    for i in range(n):
        yield i

async def keep(x: int) -> bool:
    await asyncio.sleep(0)
    return x % 3 == 0

async def main() -> None:
    print([x async for x in nums(10) if await keep(x)])
    print([await keep(x) for x in range(4)])

asyncio.run(main())
