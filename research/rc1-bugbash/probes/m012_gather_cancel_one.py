import asyncio

async def job(n: int) -> int:
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    return n

async def main() -> None:
    t1 = asyncio.create_task(job(1))
    t2 = asyncio.create_task(job(2))
    g = asyncio.gather(t1, t2)
    t2.cancel()
    try:
        print(await g)
    except asyncio.CancelledError:
        print("gather cancelled", t1.done(), t2.cancelled())

asyncio.run(main())
