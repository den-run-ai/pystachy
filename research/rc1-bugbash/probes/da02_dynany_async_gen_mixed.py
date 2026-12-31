# pystachy: dynamic-any
import asyncio

async def gen():
    yield 1
    yield "s"
    yield [3]

async def main():
    print([x async for x in gen()])

asyncio.run(main())
