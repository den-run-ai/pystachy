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
            await ev.wait()
            log.append("a1" + ' saw ev')
            await ev.wait()
            log.append("a2" + ' saw ev')
            await ev.wait()
            log.append("a3" + ' saw ev')
            try:
                await asyncio.sleep(0)
                raise ValueError("a4")
            except ValueError as e:
                log.append('caught ' + str(e))
            q.put_nowait("a5")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            async with sem:
                log.append("b0" + '+S')
                await asyncio.sleep(0)
            log.append("b1")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    async def task_c() -> str:
        try:
            await asyncio.sleep(0)
            try:
                    total[0] += 11
                    await asyncio.sleep(0)
                    log.append("c10" + '=' + str(total[0]))
                    await asyncio.sleep(0)
            finally:
                log.append("c1" + ' fin')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("c2" + ' timeout')
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    async def task_d() -> str:
        try:
            async with lock:
                log.append("d0" + '+L')
                await asyncio.sleep(0)
                log.append("d0" + '-L')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("d1" + ' timeout')
            total[0] += 3
            await asyncio.sleep(0)
            log.append("d2" + '=' + str(total[0]))
            r = await helper("d3", 0)
            log.append(r)
            q.put_nowait("d4")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('d cancelled')
            raise
        return 'd done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c()), asyncio.create_task(task_d())]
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
