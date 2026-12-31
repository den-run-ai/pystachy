import asyncio


async def helper(tag: str, n: int) -> str:
    for _ in range(n):
        await asyncio.sleep(0)
    return tag + ' helped'


async def main() -> None:
    log: list[str] = []
    total = [0]
    lock = asyncio.Lock()
    sem = asyncio.Semaphore(2)
    ev = asyncio.Event()
    q: asyncio.Queue[str] = asyncio.Queue()

    async def task_a() -> str:
        try:
            try:
                    q.put_nowait("a0")
                    await asyncio.sleep(0)
                    q.put_nowait("a1")
                    await asyncio.sleep(0)
            finally:
                log.append("a0" + ' fin')
            r = await helper("a1", 0)
            log.append(r)
            r = await helper("a2", 1)
            log.append(r)
            async with lock:
                log.append("a3" + '+L')
                await asyncio.sleep(0)
                log.append("a3" + '-L')
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            try:
                    log.append("b0")
                    await asyncio.sleep(0)
            finally:
                log.append("b0" + ' fin')
            await asyncio.sleep(0)
            q.put_nowait("b2")
            await asyncio.sleep(0)
            async with sem:
                log.append("b3" + '+S')
                await asyncio.sleep(0)
            total[0] += 5
            await asyncio.sleep(0)
            log.append("b4" + '=' + str(total[0]))
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b())]
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    ev.set()
    for t in tasks:
        try:
            log.append('result ' + await t)
        except asyncio.CancelledError:
            log.append('result cancelled')
    drained = []
    while not q.empty():
        drained.append(q.get_nowait())
    for entry in log:
        print(entry)
    print(drained, total[0], lock.locked())


asyncio.run(main())
