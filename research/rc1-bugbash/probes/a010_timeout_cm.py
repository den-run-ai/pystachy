import asyncio

async def main() -> None:
    try:
        async with asyncio.timeout(0.01):
            await asyncio.sleep(5)
        print("no")
    except TimeoutError:
        print("timed out")
    async with asyncio.timeout(None):
        await asyncio.sleep(0)
    print("done")

asyncio.run(main())
