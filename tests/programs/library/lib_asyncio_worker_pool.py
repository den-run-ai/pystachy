# A pool of workers shares a queue until join() sees every item done; then the workers, each
# waiting in get(), are cancelled.
import asyncio


async def worker(name: str, q: asyncio.Queue[int], done: list[str]) -> None:
    while True:
        item = await q.get()
        done.append(f"{name}:{item}")
        await asyncio.sleep(0)
        q.task_done()


async def main() -> None:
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


asyncio.run(main())
