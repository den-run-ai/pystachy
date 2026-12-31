import asyncio

async def gen(n: int):
    for i in range(n):
        await asyncio.sleep(0)
        yield i

async def main() -> None:
    out = []
    async for i in gen(10):
        if i % 2:
            continue
        if i > 6:
            break
        out.append(i)
    else:
        out.append(-1)
    print(out)

asyncio.run(main())
