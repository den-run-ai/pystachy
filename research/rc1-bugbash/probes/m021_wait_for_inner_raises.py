import asyncio

async def bad() -> int:
    await asyncio.sleep(0)
    raise ValueError("inner")

async def main() -> None:
    try:
        await asyncio.wait_for(bad(), 1)
    except ValueError as e:
        print("ValueError", e)

asyncio.run(main())
