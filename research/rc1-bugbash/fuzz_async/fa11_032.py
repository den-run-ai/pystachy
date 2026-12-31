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
            try:
                await asyncio.sleep(0)
                raise ValueError("a1")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                    async with lock:
                        log.append("a20" + '+L')
                        await asyncio.sleep(0)
                        log.append("a20" + '-L')
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("a21")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("a2" + ' fin')
            r = await helper("a3", 0)
            log.append(r)
            try:
                    q.put_nowait("a40")
                    await asyncio.sleep(0)
                    log.append("a41")
            finally:
                log.append("a4" + ' fin')
            async with lock:
                log.append("a5" + '+L')
                await asyncio.sleep(0)
                log.append("a5" + '-L')
            log.append("a6")
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            await asyncio.sleep(0)
            try:
                await asyncio.sleep(0)
                raise ValueError("b1")
            except ValueError as e:
                log.append('caught ' + str(e))
            r = await helper("b2", 0)
            log.append(r)
            r = await helper("b3", 0)
            log.append(r)
            try:
                    async with lock:
                        log.append("b40" + '+L')
                        await asyncio.sleep(0)
                        log.append("b40" + '-L')
                    await asyncio.sleep(0)
            finally:
                log.append("b4" + ' fin')
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    async def task_c() -> str:
        try:
            log.append("c0")
            try:
                    q.put_nowait("c10")
                    await asyncio.sleep(0)
                    async with lock:
                        log.append("c11" + '+L')
                        await asyncio.sleep(0)
                        log.append("c11" + '-L')
            finally:
                log.append("c1" + ' fin')
            r = await helper("c2", 0)
            log.append(r)
            total[0] += 4
            await asyncio.sleep(0)
            log.append("c3" + '=' + str(total[0]))
            log.append("c4")
            q.put_nowait("c5")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c())]
    await asyncio.sleep(0)
    await asyncio.sleep(0)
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
