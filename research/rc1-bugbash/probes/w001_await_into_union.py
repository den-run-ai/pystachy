import asyncio

async def num() -> int:
    await asyncio.sleep(0)
    return 3

async def text() -> str:
    return "t"

async def main() -> None:
    x: int | str = await num()
    print(x)
    x = await text()
    print(x)
    y: int | None = None
    y = await num()
    print(y + 1)

asyncio.run(main())
