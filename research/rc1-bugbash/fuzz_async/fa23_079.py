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
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("a1" + ' timeout')
            await asyncio.sleep(0)
            try:
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("a30")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    await asyncio.sleep(0)
            finally:
                log.append("a3" + ' fin')
            await ev.wait()
            log.append("a4" + ' saw ev')
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            log.append("b0")
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("b1" + ' timeout')
            total[0] += 3
            await asyncio.sleep(0)
            log.append("b2" + '=' + str(total[0]))
            total[0] += 4
            await asyncio.sleep(0)
            log.append("b3" + '=' + str(total[0]))
            r = await helper("b4", 0)
            log.append(r)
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
            total[0] += 2
            await asyncio.sleep(0)
            log.append("c1" + '=' + str(total[0]))
            r = await helper("c2", 2)
            log.append(r)
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    async def task_d() -> str:
        try:
            try:
                    async with lock:
                        log.append("d0" + '+L')
                        await asyncio.sleep(0)
                        log.append("d0" + '-L')
                    total[0] += 2
                    await asyncio.sleep(0)
                    log.append("d1" + '=' + str(total[0]))
            finally:
                log.append("d0" + ' fin')
            async with lock:
                log.append("d1" + '+L')
                await asyncio.sleep(0)
                log.append("d1" + '-L')
            total[0] += 3
            await asyncio.sleep(0)
            log.append("d2" + '=' + str(total[0]))
            total[0] += 4
            await asyncio.sleep(0)
            log.append("d3" + '=' + str(total[0]))
        except asyncio.CancelledError:
            log.append('d cancelled')
            return 'd swallowed'
        return 'd done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c()), asyncio.create_task(task_d())]
    await asyncio.sleep(0)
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
