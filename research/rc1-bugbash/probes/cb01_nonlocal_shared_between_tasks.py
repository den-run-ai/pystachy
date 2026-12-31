import asyncio

async def main() -> None:
    count = 0
    async def inc() -> None:
        nonlocal count
        for _ in range(3):
            c = count
            await asyncio.sleep(0)
            count = c + 1
    await asyncio.gather(inc(), inc())
    print(count)

asyncio.run(main())
