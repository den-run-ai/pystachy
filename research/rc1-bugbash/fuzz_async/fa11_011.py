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
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("a2" + ' timeout')
            r = await helper("a3", 0)
            log.append(r)
            r = await helper("a4", 2)
            log.append(r)
            await asyncio.sleep(0)
            q.put_nowait("a6")
            await asyncio.sleep(0)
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
            log.append("b2")
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("b3" + ' timeout')
            try:
                    total[0] += 41
                    await asyncio.sleep(0)
                    log.append("b40" + '=' + str(total[0]))
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("b41")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("b4" + ' fin')
            q.put_nowait("b5")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    async def task_c() -> str:
        try:
            q.put_nowait("c0")
            await asyncio.sleep(0)
            async with lock:
                log.append("c1" + '+L')
                await asyncio.sleep(0)
                log.append("c1" + '-L')
            async with sem:
                log.append("c2" + '+S')
                await asyncio.sleep(0)
            try:
                    log.append("c30")
                    q.put_nowait("c31")
                    await asyncio.sleep(0)
            finally:
                log.append("c3" + ' fin')
            async with lock:
                log.append("c4" + '+L')
                await asyncio.sleep(0)
                log.append("c4" + '-L')
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    async def task_d() -> str:
        try:
            async with sem:
                log.append("d0" + '+S')
                await asyncio.sleep(0)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("d1" + ' timeout')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("d2" + ' timeout')
            try:
                await asyncio.sleep(0)
                raise ValueError("d3")
            except ValueError as e:
                log.append('caught ' + str(e))
            total[0] += 5
            await asyncio.sleep(0)
            log.append("d4" + '=' + str(total[0]))
        except asyncio.CancelledError:
            log.append('d cancelled')
            raise
        return 'd done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c()), asyncio.create_task(task_d())]
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    tasks[3].cancel()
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
