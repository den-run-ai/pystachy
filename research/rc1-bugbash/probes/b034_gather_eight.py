import asyncio

async def v(x: int) -> int:
    await asyncio.sleep(0)
    return x

async def main() -> None:
    print(await asyncio.gather(v(1), v(2), v(3), v(4), v(5), v(6), v(7), v(8)))

asyncio.run(main())
