# error: 'Task' object is not iterable (compiling asyncio.tasks.wait(
# asyncio.wait() takes a collection of futures: a single task, for which CPython raises TypeError
# when the call runs, is an error at compile time; pass a list, as in asyncio.wait([t])
import asyncio


async def one() -> int:
    return 1


async def main() -> None:
    t = asyncio.create_task(one())
    try:
        await asyncio.wait(t)
    except TypeError as e:
        print(e)


asyncio.run(main())
