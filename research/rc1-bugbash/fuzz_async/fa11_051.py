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
            async with sem:
                log.append("a1" + '+S')
                await asyncio.sleep(0)
            log.append("a2")
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("a3" + ' timeout')
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            r = await helper("b0", 0)
            log.append(r)
            r = await helper("b1", 0)
            log.append(r)
            await asyncio.sleep(0)
            try:
                    q.put_nowait("b30")
                    await asyncio.sleep(0)
                    async with lock:
                        log.append("b31" + '+L')
                        await asyncio.sleep(0)
                        log.append("b31" + '-L')
            finally:
                log.append("b3" + ' fin')
            r = await helper("b4", 1)
            log.append(r)
            await ev.wait()
            log.append("b5" + ' saw ev')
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
            q.put_nowait("c1")
            await asyncio.sleep(0)
            try:
                await asyncio.sleep(0)
                raise ValueError("c2")
            except ValueError as e:
                log.append('caught ' + str(e))
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c())]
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
