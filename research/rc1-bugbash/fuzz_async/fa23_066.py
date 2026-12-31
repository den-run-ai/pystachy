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
            q.put_nowait("a2")
            await asyncio.sleep(0)
            try:
                    async with lock:
                        log.append("a30" + '+L')
                        await asyncio.sleep(0)
                        log.append("a30" + '-L')
                    log.append("a31")
            finally:
                log.append("a3" + ' fin')
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("b0" + ' timeout')
            await ev.wait()
            log.append("b1" + ' saw ev')
            async with lock:
                log.append("b2" + '+L')
                await asyncio.sleep(0)
                log.append("b2" + '-L')
            log.append("b3")
            await asyncio.sleep(0)
            q.put_nowait("b5")
            await asyncio.sleep(0)
            async with lock:
                log.append("b6" + '+L')
                await asyncio.sleep(0)
                log.append("b6" + '-L')
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    async def task_c() -> str:
        try:
            await ev.wait()
            log.append("c0" + ' saw ev')
            log.append("c1")
            try:
                    log.append("c20")
                    await asyncio.sleep(0)
            finally:
                log.append("c2" + ' fin')
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    async def task_d() -> str:
        try:
            await asyncio.sleep(0)
            await ev.wait()
            log.append("d1" + ' saw ev')
            log.append("d2")
            log.append("d3")
        except asyncio.CancelledError:
            log.append('d cancelled')
            raise
        return 'd done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c()), asyncio.create_task(task_d())]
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
