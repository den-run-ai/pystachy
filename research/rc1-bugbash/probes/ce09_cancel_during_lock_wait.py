import asyncio

async def holder(lock: asyncio.Lock, ev: asyncio.Event) -> None:
    async with lock:
        await ev.wait()

async def waiter(lock: asyncio.Lock, log: list[str]) -> None:
    try:
        async with lock:
            log.append("waiter got lock")
    except asyncio.CancelledError:
        log.append("waiter cancelled")
        raise

async def main() -> None:
    lock = asyncio.Lock()
    ev = asyncio.Event()
    log: list[str] = []
    h = asyncio.create_task(holder(lock, ev))
    await asyncio.sleep(0)
    w = asyncio.create_task(waiter(lock, log))
    await asyncio.sleep(0)
    w.cancel()
    ev.set()
    await h
    try:
        await w
    except asyncio.CancelledError:
        pass
    print(log, lock.locked())

asyncio.run(main())
