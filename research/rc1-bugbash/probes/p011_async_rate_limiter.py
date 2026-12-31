import asyncio

async def limited(sem, i, log):
    async with sem:
        log.append(f"start{i}")
        await asyncio.sleep(0)
        log.append(f"end{i}")
        return i * i

async def main():
    sem = asyncio.Semaphore(2)
    log = []
    res = await asyncio.gather(*(limited(sem, i, log) for i in range(4)))
    print(res)
    print(log)

asyncio.run(main())
