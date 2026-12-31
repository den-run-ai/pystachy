import asyncio

async def ok(log: list[str]) -> int:
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    log.append("ok finished")
    return 1

async def bad() -> int:
    raise ValueError("bad")

async def main() -> None:
    log: list[str] = []
    try:
        await asyncio.gather(ok(log), bad())
    except ValueError:
        log.append("caught")
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    print(log)

asyncio.run(main())
