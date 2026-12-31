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
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("a1" + ' timeout')
            log.append("a2")
            log.append("a3")
            try:
                await asyncio.sleep(0)
                raise ValueError("a4")
            except ValueError as e:
                log.append('caught ' + str(e))
            await ev.wait()
            log.append("a5" + ' saw ev')
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            async with sem:
                log.append("b0" + '+S')
                await asyncio.sleep(0)
            log.append("b1")
            total[0] += 3
            await asyncio.sleep(0)
            log.append("b2" + '=' + str(total[0]))
            r = await helper("b3", 0)
            log.append(r)
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    async def task_c() -> str:
        try:
            q.put_nowait("c0")
            await asyncio.sleep(0)
            async with sem:
                log.append("c1" + '+S')
                await asyncio.sleep(0)
            async with sem:
                log.append("c2" + '+S')
                await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    async def task_d() -> str:
        try:
            log.append("d0")
            try:
                    total[0] += 11
                    await asyncio.sleep(0)
                    log.append("d10" + '=' + str(total[0]))
                    log.append("d11")
            finally:
                log.append("d1" + ' fin')
            try:
                    async with lock:
                        log.append("d20" + '+L')
                        await asyncio.sleep(0)
                        log.append("d20" + '-L')
                    log.append("d21")
            finally:
                log.append("d2" + ' fin')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("d3" + ' timeout')
            try:
                    q.put_nowait("d40")
                    await asyncio.sleep(0)
                    async with lock:
                        log.append("d41" + '+L')
                        await asyncio.sleep(0)
                        log.append("d41" + '-L')
            finally:
                log.append("d4" + ' fin')
            total[0] += 6
            await asyncio.sleep(0)
            log.append("d5" + '=' + str(total[0]))
            async with lock:
                log.append("d6" + '+L')
                await asyncio.sleep(0)
                log.append("d6" + '-L')
        except asyncio.CancelledError:
            log.append('d cancelled')
            return 'd swallowed'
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
