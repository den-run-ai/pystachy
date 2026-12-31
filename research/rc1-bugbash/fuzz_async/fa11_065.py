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
                    total[0] += 2
                    await asyncio.sleep(0)
                    log.append("a1" + '=' + str(total[0]))
            finally:
                log.append("a0" + ' fin')
            total[0] += 2
            await asyncio.sleep(0)
            log.append("a1" + '=' + str(total[0]))
            q.put_nowait("a2")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            total[0] += 1
            await asyncio.sleep(0)
            log.append("b0" + '=' + str(total[0]))
            try:
                await asyncio.sleep(0)
                raise ValueError("b1")
            except ValueError as e:
                log.append('caught ' + str(e))
            await ev.wait()
            log.append("b2" + ' saw ev')
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    async def task_c() -> str:
        try:
            async with lock:
                log.append("c0" + '+L')
                await asyncio.sleep(0)
                log.append("c0" + '-L')
            async with lock:
                log.append("c1" + '+L')
                await asyncio.sleep(0)
                log.append("c1" + '-L')
            total[0] += 3
            await asyncio.sleep(0)
            log.append("c2" + '=' + str(total[0]))
            try:
                    total[0] += 31
                    await asyncio.sleep(0)
                    log.append("c30" + '=' + str(total[0]))
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("c31")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("c3" + ' fin')
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    async def task_d() -> str:
        try:
            total[0] += 1
            await asyncio.sleep(0)
            log.append("d0" + '=' + str(total[0]))
            await ev.wait()
            log.append("d1" + ' saw ev')
            q.put_nowait("d2")
            await asyncio.sleep(0)
            total[0] += 4
            await asyncio.sleep(0)
            log.append("d3" + '=' + str(total[0]))
            async with sem:
                log.append("d4" + '+S')
                await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('d cancelled')
            return 'd swallowed'
        return 'd done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c()), asyncio.create_task(task_d())]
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
