import asyncio

log: list[str] = []

async def slow():
    try:
        await asyncio.sleep(1)
        yield 1
    except asyncio.CancelledError:
        log.append("gen saw cancel")
        raise

async def consume() -> None:
    async for _ in slow():
        pass

async def main() -> None:
    t = asyncio.create_task(consume())
    await asyncio.sleep(0)
    t.cancel()
    try:
        await t
    except asyncio.CancelledError:
        log.append("consumer cancelled")
    print(log)

asyncio.run(main())
