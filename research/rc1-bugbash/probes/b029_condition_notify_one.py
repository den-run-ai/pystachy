import asyncio

async def w(c: asyncio.Condition, i: int, log: list[int]) -> None:
    async with c:
        await c.wait()
        log.append(i)

async def main() -> None:
    c = asyncio.Condition()
    log: list[int] = []
    ts = [asyncio.create_task(w(c, i, log)) for i in range(3)]
    await asyncio.sleep(0)
    for _ in range(3):
        async with c:
            c.notify(1)
        await asyncio.sleep(0)
    await asyncio.gather(*ts)
    print(log)

asyncio.run(main())
