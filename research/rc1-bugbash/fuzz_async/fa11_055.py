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
            log.append("a0")
            await ev.wait()
            log.append("a1" + ' saw ev')
            r = await helper("a2", 1)
            log.append(r)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("a3" + ' timeout')
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            await asyncio.sleep(0)
            async with sem:
                log.append("b1" + '+S')
                await asyncio.sleep(0)
            try:
                    log.append("b20")
                    async with lock:
                        log.append("b21" + '+L')
                        await asyncio.sleep(0)
                        log.append("b21" + '-L')
            finally:
                log.append("b2" + ' fin')
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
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
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("c2" + ' timeout')
            log.append("c3")
            try:
                await asyncio.sleep(0)
                raise ValueError("c4")
            except ValueError as e:
                log.append('caught ' + str(e))
            total[0] += 6
            await asyncio.sleep(0)
            log.append("c5" + '=' + str(total[0]))
            q.put_nowait("c6")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    async def task_d() -> str:
        try:
            try:
                await asyncio.sleep(0)
                raise ValueError("d0")
            except ValueError as e:
                log.append('caught ' + str(e))
            await asyncio.sleep(0)
            async with lock:
                log.append("d2" + '+L')
                await asyncio.sleep(0)
                log.append("d2" + '-L')
            await ev.wait()
            log.append("d3" + ' saw ev')
            try:
                    total[0] += 41
                    await asyncio.sleep(0)
                    log.append("d40" + '=' + str(total[0]))
                    await asyncio.sleep(0)
            finally:
                log.append("d4" + ' fin')
            total[0] += 6
            await asyncio.sleep(0)
            log.append("d5" + '=' + str(total[0]))
            try:
                    total[0] += 61
                    await asyncio.sleep(0)
                    log.append("d60" + '=' + str(total[0]))
                    q.put_nowait("d61")
                    await asyncio.sleep(0)
            finally:
                log.append("d6" + ' fin')
        except asyncio.CancelledError:
            log.append('d cancelled')
            return 'd swallowed'
        return 'd done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c()), asyncio.create_task(task_d())]
    await asyncio.sleep(0)
    tasks[3].cancel()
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
