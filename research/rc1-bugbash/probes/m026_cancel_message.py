import asyncio

async def sleeper() -> None:
    await asyncio.sleep(10)

async def main() -> None:
    t = asyncio.create_task(sleeper())
    await asyncio.sleep(0)
    t.cancel("stop now")
    try:
        await t
    except asyncio.CancelledError as e:
        print("cancelled:", e.args)

asyncio.run(main())
