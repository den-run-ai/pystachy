import asyncio

async def fetch(k: str) -> int:
    await asyncio.sleep(0)
    return len(k)

async def main() -> None:
    result = {}
    for k in ["a", "bb", "ccc"]:
        result[k] = await fetch(k)
    print(result)

asyncio.run(main())
