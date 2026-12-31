import asyncio

class U:
    @staticmethod
    async def double(x: int) -> int:
        await asyncio.sleep(0)
        return 2 * x

async def main() -> None:
    print(await U.double(4), await U().double(5))

asyncio.run(main())
