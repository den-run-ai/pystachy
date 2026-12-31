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
            total[0] += 2
            await asyncio.sleep(0)
            log.append("a1" + '=' + str(total[0]))
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("a2" + ' timeout')
            await ev.wait()
            log.append("a3" + ' saw ev')
            log.append("a4")
            async with lock:
                log.append("a5" + '+L')
                await asyncio.sleep(0)
                log.append("a5" + '-L')
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            log.append("b0")
            try:
                await asyncio.sleep(0)
                raise ValueError("b1")
            except ValueError as e:
                log.append('caught ' + str(e))
            q.put_nowait("b2")
            await asyncio.sleep(0)
            async with lock:
                log.append("b3" + '+L')
                await asyncio.sleep(0)
                log.append("b3" + '-L')
            try:
                await asyncio.sleep(0)
                raise ValueError("b4")
            except ValueError as e:
                log.append('caught ' + str(e))
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    async def task_c() -> str:
        try:
            q.put_nowait("c0")
            await asyncio.sleep(0)
            total[0] += 2
            await asyncio.sleep(0)
            log.append("c1" + '=' + str(total[0]))
            async with sem:
                log.append("c2" + '+S')
                await asyncio.sleep(0)
            r = await helper("c3", 0)
            log.append(r)
            try:
                    q.put_nowait("c40")
                    await asyncio.sleep(0)
                    log.append("c41")
            finally:
                log.append("c4" + ' fin')
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c())]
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
