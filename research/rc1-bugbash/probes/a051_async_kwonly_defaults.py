import asyncio

async def fmt(x: int, *, width: int = 4, fill: str = "0") -> str:
    await asyncio.sleep(0)
    return str(x).rjust(width, fill)

async def main() -> None:
    print(await fmt(7), await fmt(7, width=2), await fmt(7, fill="*"))

asyncio.run(main())
