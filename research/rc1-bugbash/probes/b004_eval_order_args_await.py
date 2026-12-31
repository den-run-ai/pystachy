import asyncio

log: list[str] = []

async def v(name: str, n: int) -> int:
    log.append(name)
    await asyncio.sleep(0)
    return n

def combine(a: int, b: int, c: int) -> int:
    return a * 100 + b * 10 + c

async def main() -> None:
    r = combine(await v("a", 1), await v("b", 2), await v("c", 3))
    print(r, log)

asyncio.run(main())
