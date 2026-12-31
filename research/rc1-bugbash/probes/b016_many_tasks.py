import asyncio

async def w(i: int) -> int:
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    return i % 7

async def main() -> None:
    rs = await asyncio.gather(*[w(i) for i in range(2000)])
    print(sum(rs), len(rs))

asyncio.run(main())
