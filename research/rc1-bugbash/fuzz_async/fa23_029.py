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
            async with lock:
                log.append("a1" + '+L')
                await asyncio.sleep(0)
                log.append("a1" + '-L')
            r = await helper("a2", 2)
            log.append(r)
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            q.put_nowait("b0")
            await asyncio.sleep(0)
            async with lock:
                log.append("b1" + '+L')
                await asyncio.sleep(0)
                log.append("b1" + '-L')
            try:
                await asyncio.sleep(0)
                raise ValueError("b2")
            except ValueError as e:
                log.append('caught ' + str(e))
            total[0] += 4
            await asyncio.sleep(0)
            log.append("b3" + '=' + str(total[0]))
            async with lock:
                log.append("b4" + '+L')
                await asyncio.sleep(0)
                log.append("b4" + '-L')
            async with lock:
                log.append("b5" + '+L')
                await asyncio.sleep(0)
                log.append("b5" + '-L')
            r = await helper("b6", 0)
            log.append(r)
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b())]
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
