import asyncio

async def quick() -> int:
    return 5

async def main() -> None:
    t = asyncio.create_task(quick())
    await asyncio.sleep(0)
    print(t.done(), await asyncio.wait_for(t, 0.001))

asyncio.run(main())
