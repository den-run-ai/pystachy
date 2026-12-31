import asyncio
import gmod

async def bump() -> None:
    await asyncio.sleep(0)
    gmod.COUNT += 1

async def main() -> None:
    await asyncio.gather(*[bump() for _ in range(5)])
    print(gmod.COUNT, gmod.get())

asyncio.run(main())
