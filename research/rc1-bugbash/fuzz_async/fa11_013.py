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
            r = await helper("a1", 1)
            log.append(r)
            async with sem:
                log.append("a2" + '+S')
                await asyncio.sleep(0)
            total[0] += 4
            await asyncio.sleep(0)
            log.append("a3" + '=' + str(total[0]))
            try:
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("a40")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    async with lock:
                        log.append("a41" + '+L')
                        await asyncio.sleep(0)
                        log.append("a41" + '-L')
            finally:
                log.append("a4" + ' fin')
            log.append("a5")
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            try:
                    await asyncio.sleep(0)
                    total[0] += 2
                    await asyncio.sleep(0)
                    log.append("b1" + '=' + str(total[0]))
            finally:
                log.append("b0" + ' fin')
            q.put_nowait("b1")
            await asyncio.sleep(0)
            try:
                    async with lock:
                        log.append("b20" + '+L')
                        await asyncio.sleep(0)
                        log.append("b20" + '-L')
                    async with lock:
                        log.append("b21" + '+L')
                        await asyncio.sleep(0)
                        log.append("b21" + '-L')
            finally:
                log.append("b2" + ' fin')
            async with sem:
                log.append("b3" + '+S')
                await asyncio.sleep(0)
            try:
                    await asyncio.sleep(0)
                    total[0] += 42
                    await asyncio.sleep(0)
                    log.append("b41" + '=' + str(total[0]))
            finally:
                log.append("b4" + ' fin')
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            try:
                await asyncio.sleep(0)
                raise ValueError("c0")
            except ValueError as e:
                log.append('caught ' + str(e))
            await asyncio.sleep(0)
            q.put_nowait("c2")
            await asyncio.sleep(0)
            try:
                await asyncio.sleep(0)
                raise ValueError("c3")
            except ValueError as e:
                log.append('caught ' + str(e))
            async with lock:
                log.append("c4" + '+L')
                await asyncio.sleep(0)
                log.append("c4" + '-L')
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c())]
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
