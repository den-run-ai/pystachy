import asyncio

async def forever(log: list[str]) -> None:
    try:
        while True:
            await asyncio.sleep(0)
    except asyncio.CancelledError:
        log.append("cancelled")
        raise

async def main() -> None:
    log: list[str] = []
    t = asyncio.create_task(forever(log))
    await asyncio.sleep(0)
    t.cancel()
    try:
        await t
    except asyncio.CancelledError:
        log.append("main saw")
    print(log, t.cancelled())

asyncio.run(main())
