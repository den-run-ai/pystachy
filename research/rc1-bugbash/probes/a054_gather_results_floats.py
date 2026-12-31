import asyncio

async def half(x: int) -> float:
    await asyncio.sleep(0)
    return x / 2

async def main() -> None:
    print(await asyncio.gather(half(1), half(2), half(3)))

asyncio.run(main())
