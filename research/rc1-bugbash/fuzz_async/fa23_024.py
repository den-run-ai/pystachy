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
            await ev.wait()
            log.append("a0" + ' saw ev')
            log.append("a1")
            q.put_nowait("a2")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            try:
                await asyncio.sleep(0)
                raise ValueError("b0")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                await asyncio.sleep(0)
                raise ValueError("b1")
            except ValueError as e:
                log.append('caught ' + str(e))
            await asyncio.sleep(0)
            async with sem:
                log.append("b3" + '+S')
                await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    async def task_c() -> str:
        try:
            try:
                await asyncio.sleep(0)
                raise ValueError("c0")
            except ValueError as e:
                log.append('caught ' + str(e))
            await ev.wait()
            log.append("c1" + ' saw ev')
            log.append("c2")
            async with lock:
                log.append("c3" + '+L')
                await asyncio.sleep(0)
                log.append("c3" + '-L')
            await ev.wait()
            log.append("c4" + ' saw ev')
            try:
                await asyncio.sleep(0)
                raise ValueError("c5")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                await asyncio.sleep(0)
                raise ValueError("c6")
            except ValueError as e:
                log.append('caught ' + str(e))
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c())]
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
