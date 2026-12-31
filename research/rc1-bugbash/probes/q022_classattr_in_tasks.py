import asyncio

class Stats:
    hits = 0

async def hit(n: int) -> None:
    for _ in range(n):
        await asyncio.sleep(0)
        Stats.hits += 1

async def main() -> None:
    await asyncio.gather(hit(3), hit(4))
    print(Stats.hits, Stats().hits)

asyncio.run(main())
