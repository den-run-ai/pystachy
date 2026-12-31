import asyncio

async def maybe(n: int) -> int | None:
    await asyncio.sleep(0)
    return n if n % 2 else None

async def main() -> None:
    rs = await asyncio.gather(maybe(1), maybe(2), maybe(3))
    print(rs, sum(r for r in rs if r is not None))

asyncio.run(main())
