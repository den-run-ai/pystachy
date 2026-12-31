import asyncio

async def f(log: list[str]) -> str:
    try:
        await asyncio.sleep(0)
        return "body"
    finally:
        await asyncio.sleep(0)
        log.append("finally")

async def main() -> None:
    log: list[str] = []
    print(await f(log), log)

asyncio.run(main())
