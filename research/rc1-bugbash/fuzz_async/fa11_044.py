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
            r = await helper("a0", 0)
            log.append(r)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("a1" + ' timeout')
            await asyncio.sleep(0)
            await ev.wait()
            log.append("a3" + ' saw ev')
            async with lock:
                log.append("a4" + '+L')
                await asyncio.sleep(0)
                log.append("a4" + '-L')
            async with sem:
                log.append("a5" + '+S')
                await asyncio.sleep(0)
            async with lock:
                log.append("a6" + '+L')
                await asyncio.sleep(0)
                log.append("a6" + '-L')
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            try:
                    q.put_nowait("b0")
                    await asyncio.sleep(0)
                    total[0] += 2
                    await asyncio.sleep(0)
                    log.append("b1" + '=' + str(total[0]))
            finally:
                log.append("b0" + ' fin')
            await asyncio.sleep(0)
            async with lock:
                log.append("b2" + '+L')
                await asyncio.sleep(0)
                log.append("b2" + '-L')
            try:
                await asyncio.sleep(0)
                raise ValueError("b3")
            except ValueError as e:
                log.append('caught ' + str(e))
            await ev.wait()
            log.append("b4" + ' saw ev')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("b5" + ' timeout')
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b())]
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    tasks[1].cancel()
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
