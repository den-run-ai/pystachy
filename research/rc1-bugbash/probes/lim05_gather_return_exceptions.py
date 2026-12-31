import asyncio

async def bad() -> int:
    raise ValueError("x")

async def good() -> int:
    return 1

async def main() -> None:
    r = await asyncio.gather(good(), bad(), return_exceptions=True)
    print([type(x).__name__ for x in r])

asyncio.run(main())
