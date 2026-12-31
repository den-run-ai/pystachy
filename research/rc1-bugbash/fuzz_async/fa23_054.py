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
            try:
                await asyncio.sleep(0)
                raise ValueError("a1")
            except ValueError as e:
                log.append('caught ' + str(e))
            await asyncio.sleep(0)
            async with lock:
                log.append("a3" + '+L')
                await asyncio.sleep(0)
                log.append("a3" + '-L')
            async with lock:
                log.append("a4" + '+L')
                await asyncio.sleep(0)
                log.append("a4" + '-L')
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            r = await helper("b0", 1)
            log.append(r)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("b1" + ' timeout')
            r = await helper("b2", 1)
            log.append(r)
            await ev.wait()
            log.append("b3" + ' saw ev')
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            try:
                    q.put_nowait("c0")
                    await asyncio.sleep(0)
                    total[0] += 2
                    await asyncio.sleep(0)
                    log.append("c1" + '=' + str(total[0]))
            finally:
                log.append("c0" + ' fin')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("c1" + ' timeout')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("c2" + ' timeout')
            r = await helper("c3", 2)
            log.append(r)
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    async def task_d() -> str:
        try:
            async with lock:
                log.append("d0" + '+L')
                await asyncio.sleep(0)
                log.append("d0" + '-L')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("d1" + ' timeout')
            await ev.wait()
            log.append("d2" + ' saw ev')
            try:
                    total[0] += 31
                    await asyncio.sleep(0)
                    log.append("d30" + '=' + str(total[0]))
                    async with lock:
                        log.append("d31" + '+L')
                        await asyncio.sleep(0)
                        log.append("d31" + '-L')
            finally:
                log.append("d3" + ' fin')
            r = await helper("d4", 0)
            log.append(r)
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
