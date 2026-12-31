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
            async with lock:
                log.append("a1" + '+L')
                await asyncio.sleep(0)
                log.append("a1" + '-L')
            total[0] += 3
            await asyncio.sleep(0)
            log.append("a2" + '=' + str(total[0]))
            log.append("a3")
            q.put_nowait("a4")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            await asyncio.sleep(0)
            r = await helper("b1", 1)
            log.append(r)
            total[0] += 3
            await asyncio.sleep(0)
            log.append("b2" + '=' + str(total[0]))
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    async def task_c() -> str:
        try:
            await ev.wait()
            log.append("c0" + ' saw ev')
            try:
                    async with lock:
                        log.append("c10" + '+L')
                        await asyncio.sleep(0)
                        log.append("c10" + '-L')
                    total[0] += 12
                    await asyncio.sleep(0)
                    log.append("c11" + '=' + str(total[0]))
            finally:
                log.append("c1" + ' fin')
            async with sem:
                log.append("c2" + '+S')
                await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    async def task_d() -> str:
        try:
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("d0" + ' timeout')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("d1" + ' timeout')
            async with lock:
                log.append("d2" + '+L')
                await asyncio.sleep(0)
                log.append("d2" + '-L')
            async with sem:
                log.append("d3" + '+S')
                await asyncio.sleep(0)
            log.append("d4")
            try:
                await asyncio.sleep(0)
                raise ValueError("d5")
            except ValueError as e:
                log.append('caught ' + str(e))
            r = await helper("d6", 2)
            log.append(r)
        except asyncio.CancelledError:
            log.append('d cancelled')
            raise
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
