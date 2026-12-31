import asyncio

current: str | None = "a"

async def reader() -> str:
    if current is not None:
        await asyncio.sleep(0)
        if current is not None:
            return current * 2
    return "none"

async def writer() -> None:
    global current
    current = "zz"

async def main() -> None:
    print(await asyncio.gather(reader(), writer()))

asyncio.run(main())
