import asyncio

async def w(i: int, acc: list[int]) -> None:
    await asyncio.sleep(0)
    acc[0] += i

async def main() -> None:
    acc = [0]
    tasks = [asyncio.create_task(w(i, acc)) for i in range(10000)]
    await asyncio.gather(*tasks)
    print(acc[0])

asyncio.run(main())
