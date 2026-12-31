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
                    await asyncio.sleep(0)
                    total[0] += 12
                    await asyncio.sleep(0)
                    log.append("a11" + '=' + str(total[0]))
            finally:
                log.append("a1" + ' fin')
            async with sem:
                log.append("a2" + '+S')
                await asyncio.sleep(0)
            try:
                await asyncio.sleep(0)
                raise ValueError("a3")
            except ValueError as e:
                log.append('caught ' + str(e))
            log.append("a4")
            async with lock:
                log.append("a5" + '+L')
                await asyncio.sleep(0)
                log.append("a5" + '-L')
            try:
                await asyncio.sleep(0)
                raise ValueError("a6")
            except ValueError as e:
                log.append('caught ' + str(e))
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            total[0] += 1
            await asyncio.sleep(0)
            log.append("b0" + '=' + str(total[0]))
            total[0] += 2
            await asyncio.sleep(0)
            log.append("b1" + '=' + str(total[0]))
            log.append("b2")
            total[0] += 4
            await asyncio.sleep(0)
            log.append("b3" + '=' + str(total[0]))
            q.put_nowait("b4")
            await asyncio.sleep(0)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("b5" + ' timeout')
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b())]
    await asyncio.sleep(0)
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
