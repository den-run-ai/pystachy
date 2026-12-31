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
                await asyncio.sleep(0)
                raise ValueError("a1")
            except ValueError as e:
                log.append('caught ' + str(e))
            await ev.wait()
            log.append("a2" + ' saw ev')
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            log.append("b0")
            log.append("b1")
            try:
                await asyncio.sleep(0)
                raise ValueError("b2")
            except ValueError as e:
                log.append('caught ' + str(e))
            await asyncio.sleep(0)
            async with lock:
                log.append("b4" + '+L')
                await asyncio.sleep(0)
                log.append("b4" + '-L')
            log.append("b5")
            await ev.wait()
            log.append("b6" + ' saw ev')
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            total[0] += 1
            await asyncio.sleep(0)
            log.append("c0" + '=' + str(total[0]))
            await ev.wait()
            log.append("c1" + ' saw ev')
            r = await helper("c2", 0)
            log.append(r)
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    async def task_d() -> str:
        try:
            await ev.wait()
            log.append("d0" + ' saw ev')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("d1" + ' timeout')
            total[0] += 3
            await asyncio.sleep(0)
            log.append("d2" + '=' + str(total[0]))
            await ev.wait()
            log.append("d3" + ' saw ev')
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
