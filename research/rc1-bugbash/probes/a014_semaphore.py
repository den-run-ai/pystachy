import asyncio

async def worker(sem: asyncio.Semaphore, i: int, active: list[int], peak: list[int]) -> None:
    async with sem:
        active[0] += 1
        peak[0] = max(peak[0], active[0])
        await asyncio.sleep(0)
        active[0] -= 1

async def main() -> None:
    sem = asyncio.Semaphore(2)
    active = [0]
    peak = [0]
    await asyncio.gather(*[worker(sem, i, active, peak) for i in range(6)])
    print(peak[0], active[0])

asyncio.run(main())
