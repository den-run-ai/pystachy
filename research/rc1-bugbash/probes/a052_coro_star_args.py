import asyncio

async def total(*xs: int) -> int:
    await asyncio.sleep(0)
    return sum(xs)

async def main() -> None:
    nums = [1, 2, 3]
    print(await total(*nums), await total(), await total(*range(5)))

asyncio.run(main())
