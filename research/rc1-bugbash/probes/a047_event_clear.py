import asyncio

async def main() -> None:
    e = asyncio.Event()
    e.set()
    await e.wait()
    e.clear()
    print(e.is_set())
    try:
        await asyncio.wait_for(e.wait(), 0.001)
    except TimeoutError:
        print("not set")

asyncio.run(main())
