import asyncio

async def add3(a: int, b: int, c: int) -> int:
    await asyncio.sleep(0)
    return a + b + c

async def main() -> None:
    print(await add3(*map(int, "123")), await add3(*range(3)))

asyncio.run(main())
