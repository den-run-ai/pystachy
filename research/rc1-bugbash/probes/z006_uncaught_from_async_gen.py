import asyncio

async def gen():
    yield 1
    raise RuntimeError("gen broke")

async def main() -> None:
    async for v in gen():
        print("got", v)

asyncio.run(main())
