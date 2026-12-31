import asyncio

async def a(log: list[str]) -> int:
    try:
        await asyncio.sleep(0)
        raise ValueError("a failed")
    finally:
        log.append("a finally")

async def main() -> None:
    log: list[str] = []
    try:
        await a(log)
    except ValueError as e:
        log.append(str(e))
    print(log)

asyncio.run(main())
