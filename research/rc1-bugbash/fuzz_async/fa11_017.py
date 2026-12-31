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
            q.put_nowait("a0")
            await asyncio.sleep(0)
            async with lock:
                log.append("a1" + '+L')
                await asyncio.sleep(0)
                log.append("a1" + '-L')
            r = await helper("a2", 2)
            log.append(r)
            q.put_nowait("a3")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            await ev.wait()
            log.append("b0" + ' saw ev')
            r = await helper("b1", 0)
            log.append(r)
            r = await helper("b2", 0)
            log.append(r)
            try:
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("b30")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    await asyncio.sleep(0)
            finally:
                log.append("b3" + ' fin')
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    async def task_c() -> str:
        try:
            r = await helper("c0", 1)
            log.append(r)
            r = await helper("c1", 2)
            log.append(r)
            log.append("c2")
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    async def task_d() -> str:
        try:
            log.append("d0")
            r = await helper("d1", 1)
            log.append(r)
            await ev.wait()
            log.append("d2" + ' saw ev')
            await ev.wait()
            log.append("d3" + ' saw ev')
        except asyncio.CancelledError:
            log.append('d cancelled')
            raise
        return 'd done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c()), asyncio.create_task(task_d())]
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    tasks[2].cancel()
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
