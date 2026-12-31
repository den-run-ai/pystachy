# pystachy: dynamic-any
import asyncio

big = 10**6
obj = [1]

async def ident(v):
    await asyncio.sleep(0)
    return v

async def main():
    print((await ident(big)) is big, (await ident(obj)) is obj)

asyncio.run(main())
