import asyncio

async def child(log: list[str]) -> None:
    try:
        await asyncio.sleep(10)
    finally:
        log.append("cleanup start")
        await asyncio.sleep(0)
        log.append("cleanup end")

async def main() -> None:
    log: list[str] = []
    t = asyncio.create_task(child(log))
    await asyncio.sleep(0)
    t.cancel()
    try:
        await t
    except asyncio.CancelledError:
        pass
    print(log)

asyncio.run(main())
