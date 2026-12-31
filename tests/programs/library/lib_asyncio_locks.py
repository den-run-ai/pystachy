# asyncio.Lock, Event, Semaphore and BoundedSemaphore: tasks take a lock in turn through async
# with, wait for an event that another sets, share a semaphore's two places, and a bounded
# semaphore released too often raises ValueError, as an unlocked lock's release() raises
# RuntimeError.
import asyncio

log: list[str] = []


async def worker(name: str, lock: asyncio.Lock) -> None:
    async with lock:
        log.append(name + " in")
        await asyncio.sleep(0)
        log.append(name + " out")


async def waiter(name: str, ev: asyncio.Event) -> str:
    await ev.wait()
    return name + " woke"


async def limited(name: str, sem: asyncio.Semaphore) -> None:
    async with sem:
        log.append(name + " got")
        await asyncio.sleep(0)


async def main() -> None:
    lock = asyncio.Lock()
    await asyncio.gather(worker("a", lock), worker("b", lock), worker("c", lock))
    print(log, lock.locked())
    log.clear()
    ev = asyncio.Event()
    t = asyncio.gather(waiter("x", ev), waiter("y", ev))
    await asyncio.sleep(0)
    print(ev.is_set())
    ev.set()
    print(await t, ev.is_set())
    sem = asyncio.Semaphore(2)
    await asyncio.gather(limited("p", sem), limited("q", sem), limited("r", sem))
    print(log, sem.locked())
    b = asyncio.BoundedSemaphore(1)
    await b.acquire()
    b.release()
    try:
        b.release()
    except ValueError as e:
        print(e)
    cond = asyncio.Condition()
    async with cond:
        print(cond.locked())
    print(cond.locked())
    try:
        lock.release()
    except RuntimeError as e:
        print(e)


asyncio.run(main())
