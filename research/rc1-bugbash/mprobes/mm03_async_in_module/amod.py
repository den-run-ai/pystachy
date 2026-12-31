import asyncio

async def twice(x: int) -> int:
    await asyncio.sleep(0)
    return x * 2

async def count(n: int):
    for i in range(n):
        await asyncio.sleep(0)
        yield i
