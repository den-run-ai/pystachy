import asyncio

async def double(x: int) -> int:
    await asyncio.sleep(0)
    return x * 2

async def main() -> None:
    print([await double(i) for i in range(4)])
    print({i: await double(i) for i in range(3)})

asyncio.run(main())
