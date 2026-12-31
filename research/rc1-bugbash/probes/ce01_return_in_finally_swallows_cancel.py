import asyncio

async def stubborn() -> str:
    try:
        await asyncio.sleep(10)
    finally:
        return "finally won"

async def main() -> None:
    t = asyncio.create_task(stubborn())
    await asyncio.sleep(0)
    t.cancel()
    try:
        print(await t, t.cancelled())
    except asyncio.CancelledError:
        print("cancelled")

asyncio.run(main())
