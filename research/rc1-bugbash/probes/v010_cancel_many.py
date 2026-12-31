import asyncio

async def sleeper() -> None:
    await asyncio.sleep(10)

async def main() -> None:
    ts = [asyncio.create_task(sleeper()) for _ in range(1000)]
    await asyncio.sleep(0)
    for t in ts:
        t.cancel()
    rs = await asyncio.gather(*ts, return_exceptions=False) if False else None
    done = 0
    for t in ts:
        try:
            await t
        except asyncio.CancelledError:
            done += 1
    print(done)

asyncio.run(main())
