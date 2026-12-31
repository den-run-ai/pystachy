import asyncio

async def sl(d: float, name: str, log: list[str]) -> None:
    await asyncio.sleep(d)
    log.append(name)

async def main() -> None:
    log: list[str] = []
    await asyncio.gather(sl(0.03, "c", log), sl(0.01, "a", log), sl(0.02, "b", log), sl(0, "z", log))
    print(log)

asyncio.run(main())
