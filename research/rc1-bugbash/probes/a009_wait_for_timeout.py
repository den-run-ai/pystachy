import asyncio

async def slow() -> int:
    await asyncio.sleep(10)
    return 1

async def main() -> None:
    try:
        await asyncio.wait_for(slow(), timeout=0.01)
    except TimeoutError:
        print("timeout")
    r = await asyncio.wait_for(asyncio.sleep(0, result=5), timeout=1)
    print(r)

asyncio.run(main())
