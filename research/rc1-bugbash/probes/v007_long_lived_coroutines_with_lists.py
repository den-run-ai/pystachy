import asyncio

async def holder(i: int) -> int:
    data = [str(j) * 3 for j in range(200)]
    await asyncio.sleep(0)
    blob = "".join(data)
    await asyncio.sleep(0)
    return len(blob) + i

async def main() -> None:
    rs = await asyncio.gather(*[holder(i) for i in range(300)])
    print(sum(rs), rs[:3])

asyncio.run(main())
