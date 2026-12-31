import asyncio

async def bad(n: int) -> int:
    await asyncio.sleep(0)
    raise ZeroDivisionError(f"bad {n}")

async def main() -> None:
    print(await asyncio.gather(bad(1), bad(2)))

asyncio.run(main())
