import asyncio

async def f(x: int) -> int:
    await asyncio.sleep(0)
    return x + 100

async def main() -> None:
    coros = [f(i) for i in range(3)]
    print(await asyncio.gather(*coros))

asyncio.run(main())
