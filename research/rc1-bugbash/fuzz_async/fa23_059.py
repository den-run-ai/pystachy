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
            await asyncio.sleep(0)
            try:
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("a10")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    total[0] += 12
                    await asyncio.sleep(0)
                    log.append("a11" + '=' + str(total[0]))
            finally:
                log.append("a1" + ' fin')
            total[0] += 3
            await asyncio.sleep(0)
            log.append("a2" + '=' + str(total[0]))
            try:
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("a30")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("a31")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("a3" + ' fin')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("a4" + ' timeout')
            r = await helper("a5", 2)
            log.append(r)
            await ev.wait()
            log.append("a6" + ' saw ev')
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
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("b1")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("b0" + ' fin')
            r = await helper("b1", 1)
            log.append(r)
            await ev.wait()
            log.append("b2" + ' saw ev')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("b3" + ' timeout')
            total[0] += 5
            await asyncio.sleep(0)
            log.append("b4" + '=' + str(total[0]))
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            log.append("c0")
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("c1" + ' timeout')
            async with lock:
                log.append("c2" + '+L')
                await asyncio.sleep(0)
                log.append("c2" + '-L')
            async with sem:
                log.append("c3" + '+S')
                await asyncio.sleep(0)
            log.append("c4")
            async with lock:
                log.append("c5" + '+L')
                await asyncio.sleep(0)
                log.append("c5" + '-L')
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    async def task_d() -> str:
        try:
            await ev.wait()
            log.append("d0" + ' saw ev')
            log.append("d1")
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("d2" + ' timeout')
            async with sem:
                log.append("d3" + '+S')
                await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('d cancelled')
            return 'd swallowed'
        return 'd done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c()), asyncio.create_task(task_d())]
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
