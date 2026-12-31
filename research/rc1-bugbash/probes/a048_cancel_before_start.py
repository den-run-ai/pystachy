import asyncio

started = []

async def job() -> int:
    started.append(1)
    await asyncio.sleep(0)
    return 1

async def main() -> None:
    t = asyncio.create_task(job())
    t.cancel()
    try:
        await t
    except asyncio.CancelledError:
        print("cancelled", started)

asyncio.run(main())
