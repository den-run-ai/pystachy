import asyncio

async def stubborn(log: list[str]) -> str:
    try:
        await asyncio.sleep(10)
    except asyncio.CancelledError:
        log.append("ignored cancel")
    return "finished"

async def main() -> None:
    log: list[str] = []
    t = asyncio.create_task(stubborn(log))
    await asyncio.sleep(0)
    t.cancel()
    r = await t
    print(r, log, t.cancelled())

asyncio.run(main())
