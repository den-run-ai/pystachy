import asyncio

async def side(log: list[int]) -> None:
    await asyncio.sleep(0)
    log.append(1)

async def main() -> None:
    log: list[int] = []
    r = await side(log)
    print(r, log)

asyncio.run(main())
