import asyncio

async def sleeper() -> str:
    try:
        await asyncio.sleep(1)
    except asyncio.CancelledError:
        t = asyncio.current_task()
        assert t is not None
        print("cancelling", t.cancelling())
        t.uncancel()
        return "recovered"
    return "slept"

async def main() -> None:
    t = asyncio.create_task(sleeper())
    await asyncio.sleep(0)
    t.cancel()
    print(await t)

asyncio.run(main())
