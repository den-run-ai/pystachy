import asyncio

async def inner() -> int:
    await asyncio.sleep(10)
    return 1

async def outer(t: asyncio.Task[int]) -> int:
    return await t

async def main() -> None:
    t1 = asyncio.create_task(inner())
    t2 = asyncio.create_task(outer(t1))
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    t2.cancel()
    try:
        await t2
    except asyncio.CancelledError:
        pass
    print(t1.cancelled(), t2.cancelled())

asyncio.run(main())
