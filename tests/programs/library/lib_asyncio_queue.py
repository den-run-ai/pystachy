# asyncio.Queue of a named item type: a bounded queue between a producer task and a consumer,
# whose put() waits while it is full and get() while it is empty, task_done() and join(),
# put_nowait() and get_nowait() with QueueFull and QueueEmpty, and shutdown() with QueueShutDown.
import asyncio


async def producer(q: asyncio.Queue[int], n: int) -> None:
    for i in range(n):
        await q.put(i)
        print("put", i, q.qsize())
    await q.put(-1)


async def consumer(q: asyncio.Queue[int]) -> int:
    total = 0
    while True:
        item = await q.get()
        q.task_done()
        if item < 0:
            return total
        print("got", item)
        total += item


async def main() -> None:
    q: asyncio.Queue[int] = asyncio.Queue(maxsize=2)
    print(q.empty(), q.full(), q.maxsize)
    p = asyncio.create_task(producer(q, 4))
    total = await consumer(q)
    await p
    print(total)
    await q.join()
    w = asyncio.Queue[str]()
    w.put_nowait("a")
    print(w.get_nowait(), w.empty())
    try:
        w.get_nowait()
    except asyncio.QueueEmpty:
        print("empty")
    f: asyncio.Queue[int] = asyncio.Queue(1)
    f.put_nowait(1)
    try:
        f.put_nowait(2)
    except asyncio.QueueFull:
        print("full")
    f.shutdown()
    try:
        await f.put(3)
    except asyncio.QueueShutDown:
        print("shut down")
    print(f.get_nowait())
    print(str(f))


asyncio.run(main())
