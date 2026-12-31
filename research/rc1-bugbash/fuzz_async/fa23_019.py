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
            q.put_nowait("a1")
            await asyncio.sleep(0)
            async with lock:
                log.append("a2" + '+L')
                await asyncio.sleep(0)
                log.append("a2" + '-L')
            r = await helper("a3", 1)
            log.append(r)
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            async with sem:
                log.append("b0" + '+S')
                await asyncio.sleep(0)
            try:
                    q.put_nowait("b10")
                    await asyncio.sleep(0)
                    q.put_nowait("b11")
                    await asyncio.sleep(0)
            finally:
                log.append("b1" + ' fin')
            async with sem:
                log.append("b2" + '+S')
                await asyncio.sleep(0)
            r = await helper("b3", 1)
            log.append(r)
            async with sem:
                log.append("b4" + '+S')
                await asyncio.sleep(0)
            async with lock:
                log.append("b5" + '+L')
                await asyncio.sleep(0)
                log.append("b5" + '-L')
            try:
                    async with lock:
                        log.append("b60" + '+L')
                        await asyncio.sleep(0)
                        log.append("b60" + '-L')
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("b61")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("b6" + ' fin')
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    async def task_c() -> str:
        try:
            await asyncio.sleep(0)
            total[0] += 2
            await asyncio.sleep(0)
            log.append("c1" + '=' + str(total[0]))
            q.put_nowait("c2")
            await asyncio.sleep(0)
            r = await helper("c3", 0)
            log.append(r)
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    async def task_d() -> str:
        try:
            total[0] += 1
            await asyncio.sleep(0)
            log.append("d0" + '=' + str(total[0]))
            await asyncio.sleep(0)
            await ev.wait()
            log.append("d2" + ' saw ev')
            async with sem:
                log.append("d3" + '+S')
                await asyncio.sleep(0)
            log.append("d4")
            q.put_nowait("d5")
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
