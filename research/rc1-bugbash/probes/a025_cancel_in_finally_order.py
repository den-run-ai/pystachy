import asyncio

async def child(log: list[str]) -> None:
    try:
        await asyncio.sleep(1)
    finally:
        log.append("child finally")

async def main() -> None:
    log: list[str] = []
    t = asyncio.create_task(child(log))
    await asyncio.sleep(0)
    t.cancel()
    try:
        await t
    except asyncio.CancelledError:
        log.append("caught")
    print(log)

asyncio.run(main())
