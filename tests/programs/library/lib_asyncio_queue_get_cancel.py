# A task cancelled while it waits in Queue.get() gets CancelledError there, leaves the queue as it
# was, and the queue serves the next get().
import asyncio


async def getter(q: asyncio.Queue[int]) -> int:
    try:
        return await q.get()
    except asyncio.CancelledError:
        print("cancelled in get, queue size", q.qsize())
        raise


async def main() -> None:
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


asyncio.run(main())
