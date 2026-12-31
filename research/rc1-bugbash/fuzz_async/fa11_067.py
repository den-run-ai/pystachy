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
            total[0] += 2
            await asyncio.sleep(0)
            log.append("a1" + '=' + str(total[0]))
            async with lock:
                log.append("a2" + '+L')
                await asyncio.sleep(0)
                log.append("a2" + '-L')
            total[0] += 4
            await asyncio.sleep(0)
            log.append("a3" + '=' + str(total[0]))
            try:
                await asyncio.sleep(0)
                raise ValueError("a4")
            except ValueError as e:
                log.append('caught ' + str(e))
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            try:
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("b0")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    total[0] += 2
                    await asyncio.sleep(0)
                    log.append("b1" + '=' + str(total[0]))
            finally:
                log.append("b0" + ' fin')
            async with lock:
                log.append("b1" + '+L')
                await asyncio.sleep(0)
                log.append("b1" + '-L')
            try:
                    total[0] += 21
                    await asyncio.sleep(0)
                    log.append("b20" + '=' + str(total[0]))
                    async with lock:
                        log.append("b21" + '+L')
                        await asyncio.sleep(0)
                        log.append("b21" + '-L')
            finally:
                log.append("b2" + ' fin')
            async with lock:
                log.append("b3" + '+L')
                await asyncio.sleep(0)
                log.append("b3" + '-L')
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            try:
                    total[0] += 1
                    await asyncio.sleep(0)
                    log.append("c0" + '=' + str(total[0]))
                    async with lock:
                        log.append("c1" + '+L')
                        await asyncio.sleep(0)
                        log.append("c1" + '-L')
            finally:
                log.append("c0" + ' fin')
            try:
                await asyncio.sleep(0)
                raise ValueError("c1")
            except ValueError as e:
                log.append('caught ' + str(e))
            async with sem:
                log.append("c2" + '+S')
                await asyncio.sleep(0)
            async with lock:
                log.append("c3" + '+L')
                await asyncio.sleep(0)
                log.append("c3" + '-L')
            await asyncio.sleep(0)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("c5" + ' timeout')
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c())]
    await asyncio.sleep(0)
    tasks[1].cancel()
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
