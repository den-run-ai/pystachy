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
            await asyncio.sleep(0)
            await ev.wait()
            log.append("a1" + ' saw ev')
            total[0] += 3
            await asyncio.sleep(0)
            log.append("a2" + '=' + str(total[0]))
            r = await helper("a3", 1)
            log.append(r)
            r = await helper("a4", 0)
            log.append(r)
            try:
                await asyncio.sleep(0)
                raise ValueError("a5")
            except ValueError as e:
                log.append('caught ' + str(e))
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            q.put_nowait("b0")
            await asyncio.sleep(0)
            q.put_nowait("b1")
            await asyncio.sleep(0)
            try:
                await asyncio.sleep(0)
                raise ValueError("b2")
            except ValueError as e:
                log.append('caught ' + str(e))
            q.put_nowait("b3")
            await asyncio.sleep(0)
            try:
                await asyncio.sleep(0)
                raise ValueError("b4")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("b5" + ' timeout')
            try:
                    total[0] += 61
                    await asyncio.sleep(0)
                    log.append("b60" + '=' + str(total[0]))
                    await asyncio.sleep(0)
            finally:
                log.append("b6" + ' fin')
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            async with lock:
                log.append("c0" + '+L')
                await asyncio.sleep(0)
                log.append("c0" + '-L')
            r = await helper("c1", 0)
            log.append(r)
            async with sem:
                log.append("c2" + '+S')
                await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c())]
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    tasks[2].cancel()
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
