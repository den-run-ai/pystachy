import asyncio

async def fact(n: int) -> int:
    if n <= 1:
        return 1
    await asyncio.sleep(0)
    return n * await fact(n - 1)

print(asyncio.run(fact(10)))
