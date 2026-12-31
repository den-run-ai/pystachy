import asyncio

async def main() -> None:
    loop = asyncio.get_running_loop()
    async with asyncio.timeout(10) as cm:
        cm.reschedule(None)
        await asyncio.sleep(0)
    print(cm.expired())

asyncio.run(main())
