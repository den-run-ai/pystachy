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
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("a0" + ' timeout')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("a1" + ' timeout')
            r = await helper("a2", 2)
            log.append(r)
            try:
                await asyncio.sleep(0)
                raise ValueError("a3")
            except ValueError as e:
                log.append('caught ' + str(e))
            async with lock:
                log.append("a4" + '+L')
                await asyncio.sleep(0)
                log.append("a4" + '-L')
            r = await helper("a5", 1)
            log.append(r)
            async with sem:
                log.append("a6" + '+S')
                await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            log.append("b0")
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("b1" + ' timeout')
            q.put_nowait("b2")
            await asyncio.sleep(0)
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
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("c0")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("c1")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("c0" + ' fin')
            async with sem:
                log.append("c1" + '+S')
                await asyncio.sleep(0)
            try:
                    total[0] += 21
                    await asyncio.sleep(0)
                    log.append("c20" + '=' + str(total[0]))
                    log.append("c21")
            finally:
                log.append("c2" + ' fin')
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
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
