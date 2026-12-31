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
            q.put_nowait("a1")
            await asyncio.sleep(0)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("a2" + ' timeout')
            await ev.wait()
            log.append("a3" + ' saw ev')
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
            async with lock:
                log.append("b1" + '+L')
                await asyncio.sleep(0)
                log.append("b1" + '-L')
            log.append("b2")
            async with sem:
                log.append("b3" + '+S')
                await asyncio.sleep(0)
            q.put_nowait("b4")
            await asyncio.sleep(0)
            try:
                await asyncio.sleep(0)
                raise ValueError("b5")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                    log.append("b60")
                    q.put_nowait("b61")
                    await asyncio.sleep(0)
            finally:
                log.append("b6" + ' fin')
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
                    async with lock:
                        log.append("c1" + '+L')
                        await asyncio.sleep(0)
                        log.append("c1" + '-L')
            finally:
                log.append("c0" + ' fin')
            log.append("c1")
            total[0] += 3
            await asyncio.sleep(0)
            log.append("c2" + '=' + str(total[0]))
            await asyncio.sleep(0)
            async with lock:
                log.append("c4" + '+L')
                await asyncio.sleep(0)
                log.append("c4" + '-L')
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    async def task_d() -> str:
        try:
            async with lock:
                log.append("d0" + '+L')
                await asyncio.sleep(0)
                log.append("d0" + '-L')
            q.put_nowait("d1")
            await asyncio.sleep(0)
            async with sem:
                log.append("d2" + '+S')
                await asyncio.sleep(0)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("d3" + ' timeout')
            await asyncio.sleep(0)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("d5" + ' timeout')
            try:
                await asyncio.sleep(0)
                raise ValueError("d6")
            except ValueError as e:
                log.append('caught ' + str(e))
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
