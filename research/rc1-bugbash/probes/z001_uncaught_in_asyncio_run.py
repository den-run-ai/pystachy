import asyncio

async def main() -> None:
    print("start")
    await asyncio.sleep(0)
    raise ValueError("escaped main")

asyncio.run(main())
