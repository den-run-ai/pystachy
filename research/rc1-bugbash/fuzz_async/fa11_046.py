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
            await ev.wait()
            log.append("a1" + ' saw ev')
            log.append("a2")
            try:
                    await asyncio.sleep(0)
                    q.put_nowait("a31")
                    await asyncio.sleep(0)
            finally:
                log.append("a3" + ' fin')
            total[0] += 5
            await asyncio.sleep(0)
            log.append("a4" + '=' + str(total[0]))
            r = await helper("a5", 2)
            log.append(r)
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            total[0] += 1
            await asyncio.sleep(0)
            log.append("b0" + '=' + str(total[0]))
            await asyncio.sleep(0)
            q.put_nowait("b2")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    async def task_c() -> str:
        try:
            await ev.wait()
            log.append("c0" + ' saw ev')
            try:
                    async with lock:
                        log.append("c10" + '+L')
                        await asyncio.sleep(0)
                        log.append("c10" + '-L')
                    async with lock:
                        log.append("c11" + '+L')
                        await asyncio.sleep(0)
                        log.append("c11" + '-L')
            finally:
                log.append("c1" + ' fin')
            try:
                    await asyncio.sleep(0)
                    log.append("c21")
            finally:
                log.append("c2" + ' fin')
            log.append("c3")
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("c4" + ' timeout')
            try:
                await asyncio.sleep(0)
                raise ValueError("c5")
            except ValueError as e:
                log.append('caught ' + str(e))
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
