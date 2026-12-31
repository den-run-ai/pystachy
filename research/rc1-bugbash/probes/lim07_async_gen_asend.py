import asyncio

async def g():
    v = yield 1
    yield v

async def main() -> None:
    it = g()
    print(await it.asend(None))
    print(await it.asend(5))

asyncio.run(main())
