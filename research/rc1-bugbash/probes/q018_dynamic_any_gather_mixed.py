# pystachy: dynamic-any
import asyncio

async def get(v):
    await asyncio.sleep(0)
    return v

async def main():
    r = await asyncio.gather(get(1), get(2))
    print(r, sum(r))

asyncio.run(main())
