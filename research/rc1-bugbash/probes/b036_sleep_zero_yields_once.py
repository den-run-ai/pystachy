import asyncio

async def ticker(name: str, n: int, log: list[str]) -> None:
    for i in range(n):
        log.append(f"{name}{i}")
        await asyncio.sleep(0)

async def main() -> None:
    log: list[str] = []
    await asyncio.gather(ticker("a", 3, log), ticker("b", 2, log), ticker("c", 1, log))
    print(" ".join(log))

asyncio.run(main())
