import asyncio

log: list[str] = []

async def f(x: int) -> int:
    log.append(f"body {x}")
    return x

async def main() -> None:
    c = f(1)
    log.append("after call")
    r = await c
    log.append(f"result {r}")
    print(log)

asyncio.run(main())
