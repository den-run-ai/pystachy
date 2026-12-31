# pystachy: dynamic-any
import asyncio

async def a():
    await asyncio.sleep(0)
    return 1

async def b():
    await asyncio.sleep(0)
    return "two"

async def main():
    try:
        print(await asyncio.gather(a(), b()))
    except Exception as e:
        print(type(e).__name__)

asyncio.run(main())
