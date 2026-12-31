import asyncio

async def v(x: int) -> int:
    await asyncio.sleep(0)
    return x

async def main() -> None:
    vals = [await v(i) for i in range(5)]
    print(sum(vals), max(vals))

asyncio.run(main())
