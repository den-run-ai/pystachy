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
            total[0] += 2
            await asyncio.sleep(0)
            log.append("a1" + '=' + str(total[0]))
            r = await helper("a2", 0)
            log.append(r)
            try:
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("a30")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    total[0] += 32
                    await asyncio.sleep(0)
                    log.append("a31" + '=' + str(total[0]))
            finally:
                log.append("a3" + ' fin')
            await asyncio.sleep(0)
            await ev.wait()
            log.append("a5" + ' saw ev')
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            log.append("b0")
            log.append("b1")
            await asyncio.sleep(0)
            async with lock:
                log.append("b3" + '+L')
                await asyncio.sleep(0)
                log.append("b3" + '-L')
            log.append("b4")
            async with lock:
                log.append("b5" + '+L')
                await asyncio.sleep(0)
                log.append("b5" + '-L')
            log.append("b6")
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    async def task_c() -> str:
        try:
            async with lock:
                log.append("c0" + '+L')
                await asyncio.sleep(0)
                log.append("c0" + '-L')
            total[0] += 2
            await asyncio.sleep(0)
            log.append("c1" + '=' + str(total[0]))
            async with lock:
                log.append("c2" + '+L')
                await asyncio.sleep(0)
                log.append("c2" + '-L')
            log.append("c3")
            async with sem:
                log.append("c4" + '+S')
                await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    async def task_d() -> str:
        try:
            try:
                    total[0] += 1
                    await asyncio.sleep(0)
                    log.append("d0" + '=' + str(total[0]))
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("d1")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("d0" + ' fin')
            try:
                    log.append("d10")
                    q.put_nowait("d11")
                    await asyncio.sleep(0)
            finally:
                log.append("d1" + ' fin')
            await ev.wait()
            log.append("d2" + ' saw ev')
            try:
                    total[0] += 31
                    await asyncio.sleep(0)
                    log.append("d30" + '=' + str(total[0]))
                    q.put_nowait("d31")
                    await asyncio.sleep(0)
            finally:
                log.append("d3" + ' fin')
            q.put_nowait("d4")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('d cancelled')
            return 'd swallowed'
        return 'd done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c()), asyncio.create_task(task_d())]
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
