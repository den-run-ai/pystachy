import asyncio

async def lingering() -> None:
    try:
        await asyncio.sleep(10)
    except asyncio.CancelledError:
        print("lingering cancelled at shutdown")
        raise

async def main() -> None:
    asyncio.create_task(lingering())
    await asyncio.sleep(0)
    print("main returns")

asyncio.run(main())
print("after run")
