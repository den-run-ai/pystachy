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
                    async with lock:
                        log.append("a0" + '+L')
                        await asyncio.sleep(0)
                        log.append("a0" + '-L')
                    total[0] += 2
                    await asyncio.sleep(0)
                    log.append("a1" + '=' + str(total[0]))
            finally:
                log.append("a0" + ' fin')
            async with lock:
                log.append("a1" + '+L')
                await asyncio.sleep(0)
                log.append("a1" + '-L')
            try:
                    log.append("a20")
                    total[0] += 22
                    await asyncio.sleep(0)
                    log.append("a21" + '=' + str(total[0]))
            finally:
                log.append("a2" + ' fin')
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            try:
                    async with lock:
                        log.append("b0" + '+L')
                        await asyncio.sleep(0)
                        log.append("b0" + '-L')
                    total[0] += 2
                    await asyncio.sleep(0)
                    log.append("b1" + '=' + str(total[0]))
            finally:
                log.append("b0" + ' fin')
            total[0] += 2
            await asyncio.sleep(0)
            log.append("b1" + '=' + str(total[0]))
            try:
                    await asyncio.sleep(0)
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("b21")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("b2" + ' fin')
            async with lock:
                log.append("b3" + '+L')
                await asyncio.sleep(0)
                log.append("b3" + '-L')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("b4" + ' timeout')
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
