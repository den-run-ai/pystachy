import asyncio

async def main() -> None:
    x: int | None = 5
    async def reader() -> int:
        if x:
            await asyncio.sleep(0)
            return x + 1
        return -1
    t = asyncio.create_task(reader())
    await asyncio.sleep(0)
    x = 0
    try:
        print(await t)
    except TypeError:
        print("TypeError")

asyncio.run(main())
