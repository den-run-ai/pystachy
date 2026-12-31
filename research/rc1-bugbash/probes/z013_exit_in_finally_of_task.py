import asyncio
import sys

async def main() -> None:
    try:
        await asyncio.sleep(0)
        raise ValueError("v")
    finally:
        print("finally")
        sys.exit(4)

asyncio.run(main())
