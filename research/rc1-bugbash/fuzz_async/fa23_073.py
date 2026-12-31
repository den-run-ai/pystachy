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
            total[0] += 1
            await asyncio.sleep(0)
            log.append("a0" + '=' + str(total[0]))
            await ev.wait()
            log.append("a1" + ' saw ev')
            async with lock:
                log.append("a2" + '+L')
                await asyncio.sleep(0)
                log.append("a2" + '-L')
            async with lock:
                log.append("a3" + '+L')
                await asyncio.sleep(0)
                log.append("a3" + '-L')
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            async with lock:
                log.append("b0" + '+L')
                await asyncio.sleep(0)
                log.append("b0" + '-L')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("b1" + ' timeout')
            async with lock:
                log.append("b2" + '+L')
                await asyncio.sleep(0)
                log.append("b2" + '-L')
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            try:
                    total[0] += 1
                    await asyncio.sleep(0)
                    log.append("c0" + '=' + str(total[0]))
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("c1")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("c0" + ' fin')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("c1" + ' timeout')
            total[0] += 3
            await asyncio.sleep(0)
            log.append("c2" + '=' + str(total[0]))
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c())]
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
