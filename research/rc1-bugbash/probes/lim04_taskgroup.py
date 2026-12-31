import asyncio

async def job(n: int) -> int:
    await asyncio.sleep(0)
    return n

async def main() -> None:
    async with asyncio.TaskGroup() as tg:
        t1 = tg.create_task(job(1))
        t2 = tg.create_task(job(2))
    print(t1.result() + t2.result())

asyncio.run(main())
