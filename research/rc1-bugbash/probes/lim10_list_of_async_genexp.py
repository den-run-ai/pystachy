import asyncio

async def main() -> None:
    async def nums():
        yield 1
        yield 2
    ag = (x async for x in nums())
    print(sum([x async for x in ag]))

asyncio.run(main())
