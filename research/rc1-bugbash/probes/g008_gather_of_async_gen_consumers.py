import asyncio

async def gen(tag: str, n: int):
    for i in range(n):
        await asyncio.sleep(0)
        yield f"{tag}{i}"

async def collect(tag: str, n: int) -> list[str]:
    return [x async for x in gen(tag, n)]

async def main() -> None:
    print(await asyncio.gather(collect("a", 2), collect("b", 3), collect("c", 0)))

asyncio.run(main())
