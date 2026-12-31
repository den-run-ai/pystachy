import asyncio

log: list[str] = []

async def k() -> str:
    log.append("key")
    await asyncio.sleep(0)
    return "x"

async def val() -> int:
    log.append("value")
    await asyncio.sleep(0)
    return 5

async def main() -> None:
    d: dict[str, int] = {}
    d[await k()] = await val()
    print(d, log)

asyncio.run(main())
