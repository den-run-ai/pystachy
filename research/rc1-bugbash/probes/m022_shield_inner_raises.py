import asyncio

async def bad() -> int:
    await asyncio.sleep(0)
    raise KeyError("k")

async def main() -> None:
    try:
        await asyncio.shield(bad())
    except KeyError as e:
        print("KeyError", e)

asyncio.run(main())
