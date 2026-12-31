import asyncio

async def main() -> None:
    loop = asyncio.get_running_loop()
    log: list[int] = []
    for i in range(3):
        loop.call_soon(log.append, i)
    loop.call_later(0.001, log.append, 99)
    await asyncio.sleep(0.01)
    print(log)

asyncio.run(main())
