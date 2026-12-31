import asyncio

async def main() -> None:
    t = asyncio.create_task(asyncio.sleep(1))
    await asyncio.sleep(0)
    t.cancel()
    print("awaiting cancelled")
    await t

asyncio.run(main())
