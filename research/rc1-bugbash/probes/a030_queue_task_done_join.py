import asyncio

async def worker(q: asyncio.Queue[str], out: list[str]) -> None:
    while True:
        item = await q.get()
        out.append(item.upper())
        q.task_done()

async def main() -> None:
    q: asyncio.Queue[str] = asyncio.Queue()
    out: list[str] = []
    w = asyncio.create_task(worker(q, out))
    for s in ["a", "b", "c"]:
        q.put_nowait(s)
    await q.join()
    w.cancel()
    print(out, q.qsize(), q.empty())

asyncio.run(main())
