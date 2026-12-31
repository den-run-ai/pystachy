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
                    await asyncio.sleep(0)
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("a1")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("a0" + ' fin')
            await asyncio.sleep(0)
            log.append("a2")
            log.append("a3")
            await asyncio.sleep(0)
            r = await helper("a5", 1)
            log.append(r)
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            q.put_nowait("b0")
            await asyncio.sleep(0)
            await ev.wait()
            log.append("b1" + ' saw ev')
            try:
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("b20")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    async with lock:
                        log.append("b21" + '+L')
                        await asyncio.sleep(0)
                        log.append("b21" + '-L')
            finally:
                log.append("b2" + ' fin')
            r = await helper("b3", 0)
            log.append(r)
            log.append("b4")
            async with lock:
                log.append("b5" + '+L')
                await asyncio.sleep(0)
                log.append("b5" + '-L')
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            async with sem:
                log.append("c0" + '+S')
                await asyncio.sleep(0)
            try:
                    q.put_nowait("c10")
                    await asyncio.sleep(0)
                    await asyncio.sleep(0)
            finally:
                log.append("c1" + ' fin')
            q.put_nowait("c2")
            await asyncio.sleep(0)
            try:
                await asyncio.sleep(0)
                raise ValueError("c3")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                await asyncio.sleep(0)
                raise ValueError("c4")
            except ValueError as e:
                log.append('caught ' + str(e))
            await asyncio.sleep(0)
            log.append("c6")
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c())]
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    await asyncio.sleep(0)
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
