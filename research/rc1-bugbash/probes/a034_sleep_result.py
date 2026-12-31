import asyncio

async def main() -> None:
    a = await asyncio.sleep(0, "x")
    b = await asyncio.sleep(0.001, result=3)
    print(a, b)

asyncio.run(main())
