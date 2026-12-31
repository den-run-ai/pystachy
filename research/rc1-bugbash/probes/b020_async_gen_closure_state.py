import asyncio

def make(step: int):
    async def gen(n: int):
        for i in range(0, n, step):
            await asyncio.sleep(0)
            yield i
    return gen

async def main() -> None:
    g2 = make(2)
    g3 = make(3)
    print([x async for x in g2(7)], [x async for x in g3(7)])

asyncio.run(main())
