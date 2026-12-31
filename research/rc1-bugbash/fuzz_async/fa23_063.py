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
            async with sem:
                log.append("a0" + '+S')
                await asyncio.sleep(0)
            async with lock:
                log.append("a1" + '+L')
                await asyncio.sleep(0)
                log.append("a1" + '-L')
            r = await helper("a2", 1)
            log.append(r)
            log.append("a3")
            r = await helper("a4", 0)
            log.append(r)
            try:
                    q.put_nowait("a50")
                    await asyncio.sleep(0)
                    total[0] += 52
                    await asyncio.sleep(0)
                    log.append("a51" + '=' + str(total[0]))
            finally:
                log.append("a5" + ' fin')
            q.put_nowait("a6")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            r = await helper("b0", 0)
            log.append(r)
            await asyncio.sleep(0)
            try:
                    async with lock:
                        log.append("b20" + '+L')
                        await asyncio.sleep(0)
                        log.append("b20" + '-L')
                    log.append("b21")
            finally:
                log.append("b2" + ' fin')
            q.put_nowait("b3")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b())]
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    tasks[0].cancel()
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
