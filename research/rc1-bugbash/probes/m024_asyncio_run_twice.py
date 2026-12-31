import asyncio

async def f(x: int) -> int:
    await asyncio.sleep(0)
    return x + 1

print(asyncio.run(f(1)), asyncio.run(f(2)))
