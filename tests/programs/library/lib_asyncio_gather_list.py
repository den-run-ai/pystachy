# asyncio.gather(*aws) of a list of coroutines or tasks of one type: the results in the list's
# order, also for an empty list (CPython's []); the items the list held when gather() was called,
# whatever it holds later; the same coroutine or task twice gives its result twice; gather
# imported by name.
import asyncio
from asyncio import gather


async def fetch(i: int) -> int:
    await asyncio.sleep(0)
    return i * 10


async def main() -> None:
    print(await asyncio.gather(*[fetch(i) for i in range(4)]))
    coros = [fetch(i) for i in range(3)]
    print(await gather(*coros))
    none = [fetch(i) for i in range(0)]
    print(await asyncio.gather(*none))
    tasks = [asyncio.create_task(fetch(i)) for i in range(3)]
    g = asyncio.gather(*tasks)
    tasks.reverse()
    tasks.pop()
    print(await g, len(tasks))
    t = asyncio.create_task(fetch(7))
    same = [t, t, t]
    print(await asyncio.gather(*same))
    c = fetch(8)
    twice = [c, c]
    print(await asyncio.gather(*twice))


asyncio.run(main())
