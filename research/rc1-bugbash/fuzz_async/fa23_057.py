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
            r = await helper("a0", 2)
            log.append(r)
            await ev.wait()
            log.append("a1" + ' saw ev')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("a2" + ' timeout')
            async with sem:
                log.append("a3" + '+S')
                await asyncio.sleep(0)
            total[0] += 5
            await asyncio.sleep(0)
            log.append("a4" + '=' + str(total[0]))
            log.append("a5")
            q.put_nowait("a6")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("b0" + ' timeout')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("b1" + ' timeout')
            r = await helper("b2", 2)
            log.append(r)
            await asyncio.sleep(0)
            async with lock:
                log.append("b4" + '+L')
                await asyncio.sleep(0)
                log.append("b4" + '-L')
            async with lock:
                log.append("b5" + '+L')
                await asyncio.sleep(0)
                log.append("b5" + '-L')
            try:
                await asyncio.sleep(0)
                raise ValueError("b6")
            except ValueError as e:
                log.append('caught ' + str(e))
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            await ev.wait()
            log.append("c0" + ' saw ev')
            async with lock:
                log.append("c1" + '+L')
                await asyncio.sleep(0)
                log.append("c1" + '-L')
            total[0] += 3
            await asyncio.sleep(0)
            log.append("c2" + '=' + str(total[0]))
            r = await helper("c3", 1)
            log.append(r)
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c())]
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
