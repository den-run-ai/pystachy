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
            try:
                    total[0] += 21
                    await asyncio.sleep(0)
                    log.append("a20" + '=' + str(total[0]))
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("a21")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("a2" + ' fin')
            total[0] += 4
            await asyncio.sleep(0)
            log.append("a3" + '=' + str(total[0]))
            r = await helper("a4", 0)
            log.append(r)
            q.put_nowait("a5")
            await asyncio.sleep(0)
            async with lock:
                log.append("a6" + '+L')
                await asyncio.sleep(0)
                log.append("a6" + '-L')
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            r = await helper("b0", 1)
            log.append(r)
            r = await helper("b1", 2)
            log.append(r)
            total[0] += 3
            await asyncio.sleep(0)
            log.append("b2" + '=' + str(total[0]))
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
                    total[0] += 11
                    await asyncio.sleep(0)
                    log.append("c10" + '=' + str(total[0]))
                    q.put_nowait("c11")
                    await asyncio.sleep(0)
            finally:
                log.append("c1" + ' fin')
            try:
                await asyncio.sleep(0)
                raise ValueError("c2")
            except ValueError as e:
                log.append('caught ' + str(e))
            async with sem:
                log.append("c3" + '+S')
                await asyncio.sleep(0)
            q.put_nowait("c4")
            await asyncio.sleep(0)
            try:
                await asyncio.sleep(0)
                raise ValueError("c5")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                await asyncio.sleep(0)
                raise ValueError("c6")
            except ValueError as e:
                log.append('caught ' + str(e))
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c())]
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
