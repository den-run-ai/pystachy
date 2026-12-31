import asyncio

async def slow(log: list[str]) -> int:
    try:
        await asyncio.sleep(10)
    except asyncio.CancelledError:
        log.append("inner cancelled")
        raise
    return 1

async def main() -> None:
    log: list[str] = []
    try:
        await asyncio.wait_for(slow(log), 0.001)
    except TimeoutError:
        log.append("timeout")
    print(log)

asyncio.run(main())
