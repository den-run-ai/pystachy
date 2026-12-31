import asyncio

async def add(a, b):
    await asyncio.sleep(0)
    return a + b

async def main():
    x = await add(1, 2)
    s = await add("a", "b")
    f = await add(1.5, 2)
    print(x, s, f)

asyncio.run(main())
