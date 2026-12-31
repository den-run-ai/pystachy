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
            async with sem:
                log.append("a0" + '+S')
                await asyncio.sleep(0)
            q.put_nowait("a1")
            await asyncio.sleep(0)
            total[0] += 3
            await asyncio.sleep(0)
            log.append("a2" + '=' + str(total[0]))
            async with sem:
                log.append("a3" + '+S')
                await asyncio.sleep(0)
            async with sem:
                log.append("a4" + '+S')
                await asyncio.sleep(0)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("a5" + ' timeout')
            total[0] += 7
            await asyncio.sleep(0)
            log.append("a6" + '=' + str(total[0]))
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            async with sem:
                log.append("b0" + '+S')
                await asyncio.sleep(0)
            total[0] += 2
            await asyncio.sleep(0)
            log.append("b1" + '=' + str(total[0]))
            try:
                    await asyncio.sleep(0)
                    async with lock:
                        log.append("b21" + '+L')
                        await asyncio.sleep(0)
                        log.append("b21" + '-L')
            finally:
                log.append("b2" + ' fin')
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
            await asyncio.sleep(0)
            async with lock:
                log.append("c2" + '+L')
                await asyncio.sleep(0)
                log.append("c2" + '-L')
            r = await helper("c3", 1)
            log.append(r)
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c())]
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
