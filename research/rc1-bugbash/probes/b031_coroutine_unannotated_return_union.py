import asyncio

async def maybe(n):
    await asyncio.sleep(0)
    if n > 0:
        return n
    return None

async def main():
    for n in (2, 0):
        r = await maybe(n)
        if r is None:
            print("none")
        else:
            print(r + 1)

asyncio.run(main())
