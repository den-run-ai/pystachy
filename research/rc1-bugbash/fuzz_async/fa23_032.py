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
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("a1" + ' timeout')
            async with lock:
                log.append("a2" + '+L')
                await asyncio.sleep(0)
                log.append("a2" + '-L')
            q.put_nowait("a3")
            await asyncio.sleep(0)
            q.put_nowait("a4")
            await asyncio.sleep(0)
            log.append("a5")
            total[0] += 7
            await asyncio.sleep(0)
            log.append("a6" + '=' + str(total[0]))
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
                    total[0] += 11
                    await asyncio.sleep(0)
                    log.append("b10" + '=' + str(total[0]))
                    total[0] += 12
                    await asyncio.sleep(0)
                    log.append("b11" + '=' + str(total[0]))
            finally:
                log.append("b1" + ' fin')
            await ev.wait()
            log.append("b2" + ' saw ev')
            r = await helper("b3", 2)
            log.append(r)
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b())]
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
