import asyncio

async def main() -> None:
    print("go")
    await asyncio.wait_for(asyncio.sleep(1), 0.01)

asyncio.run(main())
