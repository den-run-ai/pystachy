# pystachy: dynamic-any
import asyncio

obj = object()

async def ident(v):
    await asyncio.sleep(0)
    return v

async def main():
    r = await ident(obj)
    print(r is obj)
    n = 10**12
    print((await ident(n)) == n)

asyncio.run(main())
