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
            log.append("a0")
            async with sem:
                log.append("a1" + '+S')
                await asyncio.sleep(0)
            try:
                await asyncio.sleep(0)
                raise ValueError("a2")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                await asyncio.sleep(0)
                raise ValueError("a3")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("a4" + ' timeout')
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("b0" + ' timeout')
            r = await helper("b1", 2)
            log.append(r)
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            total[0] += 1
            await asyncio.sleep(0)
            log.append("c0" + '=' + str(total[0]))
            r = await helper("c1", 2)
            log.append(r)
            r = await helper("c2", 2)
            log.append(r)
            try:
                    log.append("c30")
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("c31")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("c3" + ' fin')
            try:
                await asyncio.sleep(0)
                raise ValueError("c4")
            except ValueError as e:
                log.append('caught ' + str(e))
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    async def task_d() -> str:
        try:
            async with lock:
                log.append("d0" + '+L')
                await asyncio.sleep(0)
                log.append("d0" + '-L')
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
            async with sem:
                log.append("d4" + '+S')
                await asyncio.sleep(0)
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('d cancelled')
            raise
        return 'd done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c()), asyncio.create_task(task_d())]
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
