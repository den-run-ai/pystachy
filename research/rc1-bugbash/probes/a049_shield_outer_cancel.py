import asyncio

async def inner(log: list[str]) -> int:
    await asyncio.sleep(0.01)
    log.append("inner finished")
    return 5

async def main() -> None:
    log: list[str] = []
    t = asyncio.create_task(inner(log))
    try:
        await asyncio.wait_for(asyncio.shield(t), 0.001)
    except TimeoutError:
        log.append("timeout")
    r = await t
    print(r, log)

asyncio.run(main())
