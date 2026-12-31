import asyncio

async def waiter(ev: asyncio.Event, name: str, log: list[str]) -> None:
    await ev.wait()
    log.append(name)

async def main() -> None:
    ev = asyncio.Event()
    log: list[str] = []
    ts = [asyncio.create_task(waiter(ev, n, log)) for n in "xyz"]
    await asyncio.sleep(0)
    print(ev.is_set(), log)
    ev.set()
    await asyncio.gather(*ts)
    print(ev.is_set(), log)

asyncio.run(main())
