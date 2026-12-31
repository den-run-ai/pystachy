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
                    total[0] += 11
                    await asyncio.sleep(0)
                    log.append("a10" + '=' + str(total[0]))
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("a11")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("a1" + ' fin')
            log.append("a2")
            async with sem:
                log.append("a3" + '+S')
                await asyncio.sleep(0)
            try:
                await asyncio.sleep(0)
                raise ValueError("a4")
            except ValueError as e:
                log.append('caught ' + str(e))
            r = await helper("a5", 1)
            log.append(r)
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            r = await helper("b0", 2)
            log.append(r)
            r = await helper("b1", 0)
            log.append(r)
            q.put_nowait("b2")
            await asyncio.sleep(0)
            log.append("b3")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    async def task_c() -> str:
        try:
            r = await helper("c0", 2)
            log.append(r)
            await ev.wait()
            log.append("c1" + ' saw ev')
            try:
                await asyncio.sleep(0)
                raise ValueError("c2")
            except ValueError as e:
                log.append('caught ' + str(e))
            async with lock:
                log.append("c3" + '+L')
                await asyncio.sleep(0)
                log.append("c3" + '-L')
            async with sem:
                log.append("c4" + '+S')
                await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    async def task_d() -> str:
        try:
            r = await helper("d0", 0)
            log.append(r)
            try:
                await asyncio.sleep(0)
                raise ValueError("d1")
            except ValueError as e:
                log.append('caught ' + str(e))
            r = await helper("d2", 1)
            log.append(r)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("d3" + ' timeout')
            q.put_nowait("d4")
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            total[0] += 7
            await asyncio.sleep(0)
            log.append("d6" + '=' + str(total[0]))
        except asyncio.CancelledError:
            log.append('d cancelled')
            raise
        return 'd done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c()), asyncio.create_task(task_d())]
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
