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
            async with sem:
                log.append("a1" + '+S')
                await asyncio.sleep(0)
            total[0] += 3
            await asyncio.sleep(0)
            log.append("a2" + '=' + str(total[0]))
            await ev.wait()
            log.append("a3" + ' saw ev')
            total[0] += 5
            await asyncio.sleep(0)
            log.append("a4" + '=' + str(total[0]))
            q.put_nowait("a5")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            async with lock:
                log.append("b0" + '+L')
                await asyncio.sleep(0)
                log.append("b0" + '-L')
            await ev.wait()
            log.append("b1" + ' saw ev')
            await asyncio.sleep(0)
            await ev.wait()
            log.append("b3" + ' saw ev')
            async with sem:
                log.append("b4" + '+S')
                await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            q.put_nowait("c0")
            await asyncio.sleep(0)
            r = await helper("c1", 1)
            log.append(r)
            log.append("c2")
            await ev.wait()
            log.append("c3" + ' saw ev')
            try:
                await asyncio.sleep(0)
                raise ValueError("c4")
            except ValueError as e:
                log.append('caught ' + str(e))
            q.put_nowait("c5")
            await asyncio.sleep(0)
            async with lock:
                log.append("c6" + '+L')
                await asyncio.sleep(0)
                log.append("c6" + '-L')
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    async def task_d() -> str:
        try:
            try:
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("d0")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    await asyncio.sleep(0)
            finally:
                log.append("d0" + ' fin')
            q.put_nowait("d1")
            await asyncio.sleep(0)
            try:
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("d20")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    await asyncio.sleep(0)
            finally:
                log.append("d2" + ' fin')
        except asyncio.CancelledError:
            log.append('d cancelled')
            return 'd swallowed'
        return 'd done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c()), asyncio.create_task(task_d())]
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
