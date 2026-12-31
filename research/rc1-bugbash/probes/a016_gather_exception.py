import asyncio

async def ok(x: int) -> int:
    await asyncio.sleep(0)
    return x

async def bad(x: int) -> int:
    await asyncio.sleep(0)
    raise KeyError(x)

async def main() -> None:
    try:
        await asyncio.gather(ok(1), bad(2), ok(3))
    except KeyError as e:
        print("keyerror", e.args)

asyncio.run(main())
