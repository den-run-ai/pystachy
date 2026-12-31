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
            async with lock:
                log.append("a0" + '+L')
                await asyncio.sleep(0)
                log.append("a0" + '-L')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("a1" + ' timeout')
            r = await helper("a2", 2)
            log.append(r)
            try:
                    await asyncio.sleep(0)
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("a31")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("a3" + ' fin')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("a4" + ' timeout')
            await ev.wait()
            log.append("a5" + ' saw ev')
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            try:
                    async with lock:
                        log.append("b0" + '+L')
                        await asyncio.sleep(0)
                        log.append("b0" + '-L')
                    async with lock:
                        log.append("b1" + '+L')
                        await asyncio.sleep(0)
                        log.append("b1" + '-L')
            finally:
                log.append("b0" + ' fin')
            r = await helper("b1", 1)
            log.append(r)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("b2" + ' timeout')
            async with sem:
                log.append("b3" + '+S')
                await asyncio.sleep(0)
            q.put_nowait("b4")
            await asyncio.sleep(0)
            r = await helper("b5", 1)
            log.append(r)
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    async def task_c() -> str:
        try:
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            try:
                await asyncio.sleep(0)
                raise ValueError("c2")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                    await asyncio.sleep(0)
                    total[0] += 32
                    await asyncio.sleep(0)
                    log.append("c31" + '=' + str(total[0]))
            finally:
                log.append("c3" + ' fin')
            async with lock:
                log.append("c4" + '+L')
                await asyncio.sleep(0)
                log.append("c4" + '-L')
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c())]
    await asyncio.sleep(0)
    await asyncio.sleep(0)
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
