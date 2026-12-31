import asyncio
import sys

async def main() -> None:
    print("before exit")
    await asyncio.sleep(0)
    sys.exit(3)

asyncio.run(main())
print("never")
