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
            q.put_nowait("a0")
            await asyncio.sleep(0)
            async with lock:
                log.append("a1" + '+L')
                await asyncio.sleep(0)
                log.append("a1" + '-L')
            try:
                await asyncio.sleep(0)
                raise ValueError("a2")
            except ValueError as e:
                log.append('caught ' + str(e))
            total[0] += 4
            await asyncio.sleep(0)
            log.append("a3" + '=' + str(total[0]))
            async with sem:
                log.append("a4" + '+S')
                await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            log.append("b0")
            total[0] += 2
            await asyncio.sleep(0)
            log.append("b1" + '=' + str(total[0]))
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("b2" + ' timeout')
            try:
                    q.put_nowait("b30")
                    await asyncio.sleep(0)
                    total[0] += 32
                    await asyncio.sleep(0)
                    log.append("b31" + '=' + str(total[0]))
            finally:
                log.append("b3" + ' fin')
            q.put_nowait("b4")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("c0" + ' timeout')
            total[0] += 2
            await asyncio.sleep(0)
            log.append("c1" + '=' + str(total[0]))
            try:
                await asyncio.sleep(0)
                raise ValueError("c2")
            except ValueError as e:
                log.append('caught ' + str(e))
            await ev.wait()
            log.append("c3" + ' saw ev')
            r = await helper("c4", 0)
            log.append(r)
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
