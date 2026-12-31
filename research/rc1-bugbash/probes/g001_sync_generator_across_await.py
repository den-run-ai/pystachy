import asyncio

def counter(n: int):
    for i in range(n):
        yield i * 10

async def main() -> None:
    g = counter(4)
    out = []
    for v in g:
        await asyncio.sleep(0)
        out.append(v)
    print(out)

asyncio.run(main())
