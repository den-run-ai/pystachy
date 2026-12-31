# pystachy: dynamic-any
import asyncio

async def get(v):
    await asyncio.sleep(0)
    return v

async def main():
    vals = [await get(x) for x in [1, "a", 2.5, None, [1]]]
    print(vals, [type(v).__name__ for v in vals])

asyncio.run(main())
