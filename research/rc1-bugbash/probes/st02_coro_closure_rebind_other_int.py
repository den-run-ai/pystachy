import asyncio

async def main() -> None:
    x: int | None = 5
    async def reader() -> int:
        if x is not None:
            await asyncio.sleep(0)
            return x + 1
        return 0
    t = asyncio.create_task(reader())
    await asyncio.sleep(0)
    x = 41
    print(await t)

asyncio.run(main())
