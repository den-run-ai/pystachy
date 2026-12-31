import asyncio
import amod

async def main() -> None:
    print(await amod.twice(4), await asyncio.gather(amod.twice(1), amod.twice(2)))
    print([x async for x in amod.count(3)])

asyncio.run(main())
