import asyncio

async def w(b: asyncio.Barrier, i: int, log: list[str]) -> None:
    log.append(f"arrive{i}")
    await b.wait()
    log.append(f"pass{i}")

async def main() -> None:
    b = asyncio.Barrier(3)
    log: list[str] = []
    await asyncio.gather(*[w(b, i, log) for i in range(3)])
    print(log)

asyncio.run(main())
