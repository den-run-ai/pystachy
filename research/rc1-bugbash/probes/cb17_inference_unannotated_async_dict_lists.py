import asyncio

async def tag(x):
    await asyncio.sleep(0)
    return "even" if x % 2 == 0 else "odd"

async def main():
    groups = {}
    for x in range(6):
        k = await tag(x)
        if k not in groups:
            groups[k] = []
        groups[k].append(x)
    print(groups)

asyncio.run(main())
