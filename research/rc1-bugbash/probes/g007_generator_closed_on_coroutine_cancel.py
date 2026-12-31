import asyncio

log: list[str] = []

def gen():
    try:
        yield 1
        yield 2
    finally:
        log.append("gen closed")

async def user() -> None:
    g = gen()
    next(g)
    try:
        await asyncio.sleep(1)
    finally:
        g.close()

async def main() -> None:
    t = asyncio.create_task(user())
    await asyncio.sleep(0)
    t.cancel()
    try:
        await t
    except asyncio.CancelledError:
        log.append("cancelled")
    print(log)

asyncio.run(main())
