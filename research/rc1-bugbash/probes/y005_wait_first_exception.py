import asyncio

async def ok(n: int) -> int:
    for _ in range(n):
        await asyncio.sleep(0)
    return n

async def bad() -> int:
    await asyncio.sleep(0)
    raise ValueError("bad")

async def main() -> None:
    ts = [asyncio.create_task(ok(5)), asyncio.create_task(bad()), asyncio.create_task(ok(1))]
    done, pending = await asyncio.wait(ts, return_when=asyncio.FIRST_EXCEPTION)
    print(len(done), len(pending), [t.exception() is not None for t in ts if t in done])
    for t in pending:
        t.cancel()

asyncio.run(main())
