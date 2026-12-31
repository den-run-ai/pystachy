# pystachy: python-int
import asyncio

async def big() -> int:
    await asyncio.sleep(0)
    return 2**70

async def main() -> None:
    try:
        print(await big())
    except OverflowError as e:
        print("OverflowError", e)

asyncio.run(main())
