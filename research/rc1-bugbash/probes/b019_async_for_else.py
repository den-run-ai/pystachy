import asyncio

async def gen(n: int):
    for i in range(n):
        yield i

async def main() -> None:
    async for i in gen(2):
        pass
    else:
        print("else ran", i)

asyncio.run(main())
