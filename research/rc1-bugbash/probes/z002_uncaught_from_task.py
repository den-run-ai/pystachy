import asyncio

async def child() -> int:
    await asyncio.sleep(0)
    raise KeyError("child key")

async def main() -> None:
    t = asyncio.create_task(child())
    print("waiting")
    await t

asyncio.run(main())
