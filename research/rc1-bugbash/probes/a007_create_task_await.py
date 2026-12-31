import asyncio

async def square(x: int) -> int:
    await asyncio.sleep(0)
    return x * x

async def main() -> None:
    tasks = [asyncio.create_task(square(i)) for i in range(5)]
    total = 0
    for t in tasks:
        total += await t
    print(total, all(t.done() for t in tasks))

asyncio.run(main())
