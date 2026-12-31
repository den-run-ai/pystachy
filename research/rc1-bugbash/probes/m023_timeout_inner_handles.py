import asyncio

async def main() -> None:
    log = []
    try:
        async with asyncio.timeout(0.01):
            try:
                await asyncio.sleep(1)
            except asyncio.CancelledError:
                log.append("inner saw cancel")
                raise
    except TimeoutError:
        log.append("timeout")
    print(log)

asyncio.run(main())
