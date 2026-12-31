# Cancellation where a task waits: a task cancelled in Queue.get() gets CancelledError there,
# leaves the queue as it was, and the queue serves the next get(); cancelling a task that awaits
# gather() of two coroutines cancels both children, each of which sees CancelledError, and then
# the task; nested async with blocks that a cancellation unwinds call each __aexit__, the inner
# one first; and a pool of workers shares a queue until join() sees every item done, then the
# workers, each waiting in get(), are cancelled.
import asyncio


async def getter(q: asyncio.Queue[int]) -> int:
    try:
        return await q.get()
    except asyncio.CancelledError:
        print("cancelled in get, queue size", q.qsize())
        raise


async def queue_get() -> None:
    q: asyncio.Queue[int] = asyncio.Queue()
    t = asyncio.create_task(getter(q))
    await asyncio.sleep(0)
    t.cancel()
    try:
        await t
    except asyncio.CancelledError:
        print("cancelled", t.cancelled())
    q.put_nowait(5)
    print(await q.get())


async def child(i: int, log: list[str]) -> None:
    try:
        await asyncio.sleep(10)
    except asyncio.CancelledError:
        log.append(f"child {i} cancelled")
        raise


async def parent(log: list[str]) -> None:
    await asyncio.gather(child(1, log), child(2, log))


async def gather_outer() -> None:
    log: list[str] = []
    t = asyncio.create_task(parent(log))
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    t.cancel()
    try:
        await t
    except asyncio.CancelledError:
        log.append("parent cancelled")
    print(log)


class Resource:
    def __init__(self, name: str, log: list[str]) -> None:
        self.name = name
        self.log = log

    async def __aenter__(self) -> "Resource":
        self.log.append(f"open {self.name}")
        await asyncio.sleep(0)
        return self

    async def __aexit__(self, a: object, b: object, c: object) -> None:
        self.log.append(f"close {self.name}")


async def use(log: list[str]) -> None:
    async with Resource("db", log):
        async with Resource("cache", log):
            await asyncio.sleep(10)


async def async_with() -> None:
    log: list[str] = []
    t = asyncio.create_task(use(log))
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    t.cancel()
    try:
        await t
    except asyncio.CancelledError:
        log.append("cancelled")
    print(log)


async def worker(name: str, q: asyncio.Queue[int], done: list[str]) -> None:
    while True:
        item = await q.get()
        done.append(f"{name}:{item}")
        await asyncio.sleep(0)
        q.task_done()


async def worker_pool() -> None:
    q: asyncio.Queue[int] = asyncio.Queue()
    for i in range(6):
        q.put_nowait(i)
    done: list[str] = []
    workers = [asyncio.create_task(worker(f"w{k}", q, done)) for k in range(3)]
    await q.join()
    for w in workers:
        w.cancel()
    for w in workers:
        try:
            await w
        except asyncio.CancelledError:
            pass
    print(sorted(done))
    print(all(w.cancelled() for w in workers))


async def main() -> None:
    await queue_get()
    await gather_outer()
    await async_with()
    await worker_pool()


asyncio.run(main())
