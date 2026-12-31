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
            r = await helper("a0", 2)
            log.append(r)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("a1" + ' timeout')
            async with lock:
                log.append("a2" + '+L')
                await asyncio.sleep(0)
                log.append("a2" + '-L')
            try:
                await asyncio.sleep(0)
                raise ValueError("a3")
            except ValueError as e:
                log.append('caught ' + str(e))
            async with lock:
                log.append("a4" + '+L')
                await asyncio.sleep(0)
                log.append("a4" + '-L')
            log.append("a5")
            try:
                await asyncio.sleep(0)
                raise ValueError("a6")
            except ValueError as e:
                log.append('caught ' + str(e))
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            q.put_nowait("b0")
            await asyncio.sleep(0)
            async with sem:
                log.append("b1" + '+S')
                await asyncio.sleep(0)
            log.append("b2")
            try:
                    await asyncio.sleep(0)
                    log.append("b31")
            finally:
                log.append("b3" + ' fin')
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    async def task_c() -> str:
        try:
            log.append("c0")
            log.append("c1")
            total[0] += 3
            await asyncio.sleep(0)
            log.append("c2" + '=' + str(total[0]))
            await ev.wait()
            log.append("c3" + ' saw ev')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("c4" + ' timeout')
            await ev.wait()
            log.append("c5" + ' saw ev')
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    async def task_d() -> str:
        try:
            try:
                await asyncio.sleep(0)
                raise ValueError("d0")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                    async with lock:
                        log.append("d10" + '+L')
                        await asyncio.sleep(0)
                        log.append("d10" + '-L')
                    await asyncio.sleep(0)
            finally:
                log.append("d1" + ' fin')
            async with sem:
                log.append("d2" + '+S')
                await asyncio.sleep(0)
            await asyncio.sleep(0)
            try:
                await asyncio.sleep(0)
                raise ValueError("d4")
            except ValueError as e:
                log.append('caught ' + str(e))
            async with lock:
                log.append("d5" + '+L')
                await asyncio.sleep(0)
                log.append("d5" + '-L')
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
