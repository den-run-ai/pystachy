import asyncio

async def sq(x: int) -> int:
    await asyncio.sleep(0)
    return x * x

async def main() -> None:
    mk = lambda v: sq(v + 1)
    print(await mk(2), await asyncio.gather(*map(mk, [0, 1])))

asyncio.run(main())
