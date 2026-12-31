import asyncio

async def chunks(xs, n):
    for i in range(0, len(xs), n):
        await asyncio.sleep(0)
        yield xs[i:i + n]

async def main():
    async for c in chunks([1, 2, 3, 4, 5], 2):
        print(c)

asyncio.run(main())
