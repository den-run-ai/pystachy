import asyncio

async def f() -> int:
    await asyncio.sleep(0)
    return 9

async def main() -> None:
    t = asyncio.create_task(f())
    a = await t
    b = await t
    print(a, b)

asyncio.run(main())
