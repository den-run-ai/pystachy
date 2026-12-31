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
            try:
                await asyncio.sleep(0)
                raise ValueError("a1")
            except ValueError as e:
                log.append('caught ' + str(e))
            log.append("a2")
            await ev.wait()
            log.append("a3" + ' saw ev')
            await asyncio.sleep(0)
            async with lock:
                log.append("a5" + '+L')
                await asyncio.sleep(0)
                log.append("a5" + '-L')
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("b0" + ' timeout')
            async with lock:
                log.append("b1" + '+L')
                await asyncio.sleep(0)
                log.append("b1" + '-L')
            r = await helper("b2", 2)
            log.append(r)
            r = await helper("b3", 2)
            log.append(r)
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    async def task_c() -> str:
        try:
            try:
                    total[0] += 1
                    await asyncio.sleep(0)
                    log.append("c0" + '=' + str(total[0]))
                    await asyncio.sleep(0)
            finally:
                log.append("c0" + ' fin')
            try:
                await asyncio.sleep(0)
                raise ValueError("c1")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("c2" + ' timeout')
            r = await helper("c3", 2)
            log.append(r)
            q.put_nowait("c4")
            await asyncio.sleep(0)
            r = await helper("c5", 2)
            log.append(r)
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c())]
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    tasks[1].cancel()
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
