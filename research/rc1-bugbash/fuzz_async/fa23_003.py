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
            total[0] += 1
            await asyncio.sleep(0)
            log.append("a0" + '=' + str(total[0]))
            q.put_nowait("a1")
            await asyncio.sleep(0)
            r = await helper("a2", 1)
            log.append(r)
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            r = await helper("b0", 0)
            log.append(r)
            q.put_nowait("b1")
            await asyncio.sleep(0)
            async with lock:
                log.append("b2" + '+L')
                await asyncio.sleep(0)
                log.append("b2" + '-L')
            log.append("b3")
            try:
                    await asyncio.sleep(0)
                    total[0] += 42
                    await asyncio.sleep(0)
                    log.append("b41" + '=' + str(total[0]))
            finally:
                log.append("b4" + ' fin')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("b5" + ' timeout')
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            async with lock:
                log.append("c0" + '+L')
                await asyncio.sleep(0)
                log.append("c0" + '-L')
            try:
                    await asyncio.sleep(0)
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("c11")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("c1" + ' fin')
            async with lock:
                log.append("c2" + '+L')
                await asyncio.sleep(0)
                log.append("c2" + '-L')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("c3" + ' timeout')
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            async with sem:
                log.append("c6" + '+S')
                await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c())]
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
