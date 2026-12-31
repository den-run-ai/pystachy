import asyncio

async def work(log: list[str]) -> int:
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    log.append("work done")
    return 7

async def main() -> None:
    log: list[str] = []
    r = await asyncio.shield(work(log))
    print(r, log)

asyncio.run(main())
