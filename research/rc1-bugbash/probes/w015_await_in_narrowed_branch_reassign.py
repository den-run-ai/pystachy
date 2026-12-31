import asyncio

async def get(n: int) -> int | None:
    await asyncio.sleep(0)
    return n if n > 0 else None

async def main() -> None:
    total = 0
    for n in [1, 0, 2]:
        v = await get(n)
        if v is None:
            continue
        v = v * 10
        total += v
    print(total)

asyncio.run(main())
