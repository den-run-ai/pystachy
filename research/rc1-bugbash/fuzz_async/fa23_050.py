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
            await ev.wait()
            log.append("a0" + ' saw ev')
            total[0] += 2
            await asyncio.sleep(0)
            log.append("a1" + '=' + str(total[0]))
            log.append("a2")
            log.append("a3")
            async with lock:
                log.append("a4" + '+L')
                await asyncio.sleep(0)
                log.append("a4" + '-L')
            total[0] += 6
            await asyncio.sleep(0)
            log.append("a5" + '=' + str(total[0]))
            q.put_nowait("a6")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            total[0] += 1
            await asyncio.sleep(0)
            log.append("b0" + '=' + str(total[0]))
            async with lock:
                log.append("b1" + '+L')
                await asyncio.sleep(0)
                log.append("b1" + '-L')
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            async with sem:
                log.append("c0" + '+S')
                await asyncio.sleep(0)
            r = await helper("c1", 0)
            log.append(r)
            async with lock:
                log.append("c2" + '+L')
                await asyncio.sleep(0)
                log.append("c2" + '-L')
            async with sem:
                log.append("c3" + '+S')
                await asyncio.sleep(0)
            await ev.wait()
            log.append("c4" + ' saw ev')
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    async def task_d() -> str:
        try:
            async with sem:
                log.append("d0" + '+S')
                await asyncio.sleep(0)
            async with lock:
                log.append("d1" + '+L')
                await asyncio.sleep(0)
                log.append("d1" + '-L')
            await ev.wait()
            log.append("d2" + ' saw ev')
            async with sem:
                log.append("d3" + '+S')
                await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('d cancelled')
            return 'd swallowed'
        return 'd done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c()), asyncio.create_task(task_d())]
    await asyncio.sleep(0)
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
