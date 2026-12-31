import asyncio

async def v(x: int) -> int:
    await asyncio.sleep(0)
    return x

async def main() -> None:
    a = await asyncio.gather(v(1), v(2))
    b = await asyncio.gather(asyncio.gather(v(3), v(4)), asyncio.gather(v(5), v(6)))
    print(a, b)

asyncio.run(main())
