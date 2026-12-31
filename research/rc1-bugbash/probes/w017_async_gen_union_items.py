import asyncio

async def mixed():
    yield 1
    await asyncio.sleep(0)
    yield "s"

async def main() -> None:
    out: list[int | str] = []
    async for v in mixed():
        out.append(v)
    print(out)

asyncio.run(main())
