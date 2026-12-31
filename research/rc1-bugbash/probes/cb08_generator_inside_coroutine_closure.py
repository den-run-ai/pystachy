import asyncio

async def main() -> None:
    base = 10
    def gen(n: int):
        for i in range(n):
            yield base + i
    vals = []
    for v in gen(3):
        await asyncio.sleep(0)
        vals.append(v)
    base = 100
    vals.extend(gen(2))
    print(vals)

asyncio.run(main())
