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
                await asyncio.sleep(0)
                raise ValueError("a2")
            except ValueError as e:
                log.append('caught ' + str(e))
            q.put_nowait("a3")
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            total[0] += 6
            await asyncio.sleep(0)
            log.append("a5" + '=' + str(total[0]))
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("b0" + ' timeout')
            r = await helper("b1", 1)
            log.append(r)
            async with lock:
                log.append("b2" + '+L')
                await asyncio.sleep(0)
                log.append("b2" + '-L')
            total[0] += 4
            await asyncio.sleep(0)
            log.append("b3" + '=' + str(total[0]))
            try:
                    log.append("b40")
                    await asyncio.sleep(0)
            finally:
                log.append("b4" + ' fin')
            q.put_nowait("b5")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            q.put_nowait("c0")
            await asyncio.sleep(0)
            total[0] += 2
            await asyncio.sleep(0)
            log.append("c1" + '=' + str(total[0]))
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("c2" + ' timeout')
            async with lock:
                log.append("c3" + '+L')
                await asyncio.sleep(0)
                log.append("c3" + '-L')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("c4" + ' timeout')
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    async def task_d() -> str:
        try:
            q.put_nowait("d0")
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            try:
                await asyncio.sleep(0)
                raise ValueError("d2")
            except ValueError as e:
                log.append('caught ' + str(e))
            total[0] += 4
            await asyncio.sleep(0)
            log.append("d3" + '=' + str(total[0]))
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
