import asyncio

log = []

async def gen(n: int):
    for i in range(n):
        log.append(f"y{i}")
        yield i

async def main() -> None:
    async for v in gen(10):
        if v == 2:
            break
    print(log)

asyncio.run(main())
