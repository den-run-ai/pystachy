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
            try:
                await asyncio.sleep(0)
                raise ValueError("a0")
            except ValueError as e:
                log.append('caught ' + str(e))
            await asyncio.sleep(0)
            r = await helper("a2", 1)
            log.append(r)
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            await asyncio.sleep(0)
            await ev.wait()
            log.append("b1" + ' saw ev')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("b2" + ' timeout')
            try:
                await asyncio.sleep(0)
                raise ValueError("b3")
            except ValueError as e:
                log.append('caught ' + str(e))
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            r = await helper("c0", 0)
            log.append(r)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("c1" + ' timeout')
            q.put_nowait("c2")
            await asyncio.sleep(0)
            try:
                await asyncio.sleep(0)
                raise ValueError("c3")
            except ValueError as e:
                log.append('caught ' + str(e))
            log.append("c4")
            log.append("c5")
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    async def task_d() -> str:
        try:
            r = await helper("d0", 2)
            log.append(r)
            try:
                await asyncio.sleep(0)
                raise ValueError("d1")
            except ValueError as e:
                log.append('caught ' + str(e))
            q.put_nowait("d2")
            await asyncio.sleep(0)
            log.append("d3")
        except asyncio.CancelledError:
            log.append('d cancelled')
            raise
        return 'd done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c()), asyncio.create_task(task_d())]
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
