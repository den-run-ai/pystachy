import asyncio

async def job(d: float) -> float:
    await asyncio.sleep(d)
    return d

async def main() -> None:
    ts = [asyncio.create_task(job(d)) for d in (0.0, 0.5)]
    done, pending = await asyncio.wait(ts, timeout=0.05)
    print(len(done), len(pending))
    for t in pending:
        t.cancel()
    await asyncio.sleep(0)

asyncio.run(main())
