# error: 'Task' object is not iterable (compiling asyncio.tasks._AsCompletedIterator.__init__(
# asyncio.as_completed() takes an iterable of awaitables: a single task, for which CPython raises
# TypeError when the call runs, is an error at compile time; pass a list, as in as_completed([t])
import asyncio


async def one() -> int:
    return 1


async def main() -> None:
    t = asyncio.create_task(one())
    for c in asyncio.as_completed(t):
        print(await c)


asyncio.run(main())
