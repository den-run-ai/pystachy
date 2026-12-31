import asyncio

async def a() -> int:
    return 1

async def b() -> str:
    return "b"

async def main() -> None:
    x, y = await asyncio.gather(a(), b())
    print(x, y)

asyncio.run(main())
