import asyncio

current: str | None = "a"

async def reader() -> str:
    if current is not None:
        await asyncio.sleep(0)
        return current * 2
    return "none"

async def writer() -> None:
    global current
    current = "zz"

async def main() -> None:
    t = asyncio.create_task(reader())
    await asyncio.sleep(0)
    await writer()
    print(await t)

asyncio.run(main())
