import asyncio

async def build(prefix: str, *parts: str, sep: str = "-") -> str:
    await asyncio.sleep(0)
    return prefix + sep.join(parts)

async def main() -> None:
    print(await build(">", "a", "b"), await build("#", sep="+"), await build("", "x", "y", "z", sep=""))

asyncio.run(main())
