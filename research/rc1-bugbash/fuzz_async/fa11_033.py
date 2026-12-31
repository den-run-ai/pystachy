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
            await ev.wait()
            log.append("a2" + ' saw ev')
            try:
                await asyncio.sleep(0)
                raise ValueError("a3")
            except ValueError as e:
                log.append('caught ' + str(e))
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            r = await helper("b0", 1)
            log.append(r)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("b1" + ' timeout')
            await ev.wait()
            log.append("b2" + ' saw ev')
            total[0] += 4
            await asyncio.sleep(0)
            log.append("b3" + '=' + str(total[0]))
            total[0] += 5
            await asyncio.sleep(0)
            log.append("b4" + '=' + str(total[0]))
            total[0] += 6
            await asyncio.sleep(0)
            log.append("b5" + '=' + str(total[0]))
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    async def task_c() -> str:
        try:
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("c0" + ' timeout')
            r = await helper("c1", 2)
            log.append(r)
            log.append("c2")
            try:
                    await asyncio.sleep(0)
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("c31")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("c3" + ' fin')
            async with sem:
                log.append("c4" + '+S')
                await asyncio.sleep(0)
            total[0] += 6
            await asyncio.sleep(0)
            log.append("c5" + '=' + str(total[0]))
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    async def task_d() -> str:
        try:
            log.append("d0")
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("d1" + ' timeout')
            r = await helper("d2", 2)
            log.append(r)
            await asyncio.sleep(0)
            r = await helper("d4", 1)
            log.append(r)
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('d cancelled')
            return 'd swallowed'
        return 'd done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c()), asyncio.create_task(task_d())]
    await asyncio.sleep(0)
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
