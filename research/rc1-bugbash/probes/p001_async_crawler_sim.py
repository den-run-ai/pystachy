import asyncio

LINKS = {"/": ["/a", "/b"], "/a": ["/c", "/"], "/b": ["/c", "/d"], "/c": [], "/d": ["/a"]}

async def fetch(path):
    await asyncio.sleep(0)
    return LINKS.get(path, [])

async def crawl(start, workers=2):
    seen = {start}
    q = asyncio.Queue()
    q.put_nowait(start)
    order = []

    async def worker(name):
        while True:
            p = await q.get()
            order.append(p)
            for link in await fetch(p):
                if link not in seen:
                    seen.add(link)
                    q.put_nowait(link)
            q.task_done()

    tasks = [asyncio.create_task(worker(i)) for i in range(workers)]
    await q.join()
    for t in tasks:
        t.cancel()
    return order

print(asyncio.run(crawl("/")))
