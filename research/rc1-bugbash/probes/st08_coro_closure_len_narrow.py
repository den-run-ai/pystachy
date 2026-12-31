import asyncio

async def main() -> None:
    items: list[int] | None = [1, 2]
    async def count() -> int:
        if items is not None:
            await asyncio.sleep(0)
            return len(items)
        return -1
    t = asyncio.create_task(count())
    await asyncio.sleep(0)
    items = [9, 9, 9]
    print(await t)

asyncio.run(main())
