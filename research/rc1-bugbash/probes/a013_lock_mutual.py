import asyncio

async def worker(lock: asyncio.Lock, name: str, log: list[str]) -> None:
    async with lock:
        log.append(name + "+")
        await asyncio.sleep(0)
        log.append(name + "-")

async def main() -> None:
    lock = asyncio.Lock()
    log: list[str] = []
    await asyncio.gather(worker(lock, "a", log), worker(lock, "b", log))
    print(log, lock.locked())

asyncio.run(main())
