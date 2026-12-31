import asyncio

log: list[str] = []

async def gen(name: str, n: int):
    for i in range(n):
        log.append(f"{name}{i}")
        await asyncio.sleep(0)
        yield i

async def consume(name: str) -> int:
    t = 0
    async for v in gen(name, 3):
        t += v
    return t

async def main() -> None:
    print(await asyncio.gather(consume("a"), consume("b")), log)

asyncio.run(main())
