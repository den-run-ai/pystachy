import asyncio

current: str | None = "a"

async def reader() -> str:
    if current is not None:
        await asyncio.sleep(0)
        try:
            return current * 2
        except TypeError:
            return "TypeError"
    return "none"

async def main() -> None:
    global current
    t = asyncio.create_task(reader())
    await asyncio.sleep(0)
    current = None
    print(await t)

asyncio.run(main())
