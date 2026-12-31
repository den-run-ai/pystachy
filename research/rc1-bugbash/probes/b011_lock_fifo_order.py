import asyncio

async def w(lock: asyncio.Lock, name: str, log: list[str]) -> None:
    async with lock:
        log.append(name)
        await asyncio.sleep(0)

async def main() -> None:
    lock = asyncio.Lock()
    log: list[str] = []
    await asyncio.gather(*[w(lock, n, log) for n in "abcde"])
    print("".join(log))

asyncio.run(main())
