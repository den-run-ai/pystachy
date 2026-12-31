import asyncio

async def w(ev: asyncio.Event, i: int, log: list[int]) -> None:
    await ev.wait()
    log.append(i)

async def main() -> None:
    ev = asyncio.Event()
    log: list[int] = []
    ts = [asyncio.create_task(w(ev, i, log)) for i in range(5)]
    await asyncio.sleep(0)
    ev.set()
    await asyncio.gather(*ts)
    print(log)

asyncio.run(main())
