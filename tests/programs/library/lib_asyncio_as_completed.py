# asyncio.as_completed(): plain iteration gives coroutines of the results in completion order,
# async for gives the futures.
import asyncio


async def steps(n: int) -> int:
    for _ in range(n):
        await asyncio.sleep(0)
    return n * 10


async def main() -> None:
    for c in asyncio.as_completed([steps(3), steps(1), steps(2)]):
        print("result", await c)
    tasks = [asyncio.create_task(steps(n)) for n in (2, 1)]
    async for t in asyncio.as_completed(tasks):
        print("task", t.result(), t is tasks[1] or t is tasks[0])


asyncio.run(main())
