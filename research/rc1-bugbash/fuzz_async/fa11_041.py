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
            async with sem:
                log.append("a0" + '+S')
                await asyncio.sleep(0)
            try:
                    q.put_nowait("a10")
                    await asyncio.sleep(0)
                    await asyncio.sleep(0)
            finally:
                log.append("a1" + ' fin')
            q.put_nowait("a2")
            await asyncio.sleep(0)
            total[0] += 4
            await asyncio.sleep(0)
            log.append("a3" + '=' + str(total[0]))
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            async with sem:
                log.append("b0" + '+S')
                await asyncio.sleep(0)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("b1" + ' timeout')
            log.append("b2")
            r = await helper("b3", 1)
            log.append(r)
            try:
                await asyncio.sleep(0)
                raise ValueError("b4")
            except ValueError as e:
                log.append('caught ' + str(e))
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    async def task_c() -> str:
        try:
            log.append("c0")
            try:
                    total[0] += 11
                    await asyncio.sleep(0)
                    log.append("c10" + '=' + str(total[0]))
                    log.append("c11")
            finally:
                log.append("c1" + ' fin')
            q.put_nowait("c2")
            await asyncio.sleep(0)
            r = await helper("c3", 1)
            log.append(r)
            r = await helper("c4", 0)
            log.append(r)
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c())]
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
