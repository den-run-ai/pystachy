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
                    async with lock:
                        log.append("a10" + '+L')
                        await asyncio.sleep(0)
                        log.append("a10" + '-L')
                    await asyncio.sleep(0)
            finally:
                log.append("a1" + ' fin')
            try:
                await asyncio.sleep(0)
                raise ValueError("a2")
            except ValueError as e:
                log.append('caught ' + str(e))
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
                    await asyncio.sleep(0)
                    await asyncio.sleep(0)
            finally:
                log.append("b1" + ' fin')
            async with lock:
                log.append("b2" + '+L')
                await asyncio.sleep(0)
                log.append("b2" + '-L')
            try:
                await asyncio.sleep(0)
                raise ValueError("b3")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("b4" + ' timeout')
            q.put_nowait("b5")
            await asyncio.sleep(0)
            await asyncio.sleep(0)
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
