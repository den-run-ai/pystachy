import asyncio

async def g():
    yield 1
    yield 2

async def main() -> None:
    it = g()
    print(await it.__anext__())
    async for v in it:
        print(v)

asyncio.run(main())
