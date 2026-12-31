import asyncio

async def f() -> int:
    await asyncio.sleep(0)
    return 3

async def main() -> None:
    c = f()
    print(await asyncio.gather(c, c))

asyncio.run(main())
