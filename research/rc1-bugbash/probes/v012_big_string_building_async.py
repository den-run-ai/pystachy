import asyncio

async def piece(i: int) -> str:
    await asyncio.sleep(0)
    return chr(97 + i % 26) * (i % 7)

async def main() -> None:
    parts = await asyncio.gather(*[piece(i) for i in range(3000)])
    s = "".join(parts)
    print(len(s), s[:20], s.count("a"))

asyncio.run(main())
