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
                    total[0] += 1
                    await asyncio.sleep(0)
                    log.append("a0" + '=' + str(total[0]))
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("a1")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("a0" + ' fin')
            await asyncio.sleep(0)
            await ev.wait()
            log.append("a2" + ' saw ev')
            log.append("a3")
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            try:
                    log.append("b0")
                    q.put_nowait("b1")
                    await asyncio.sleep(0)
            finally:
                log.append("b0" + ' fin')
            log.append("b1")
            async with lock:
                log.append("b2" + '+L')
                await asyncio.sleep(0)
                log.append("b2" + '-L')
            r = await helper("b3", 1)
            log.append(r)
            try:
                    total[0] += 41
                    await asyncio.sleep(0)
                    log.append("b40" + '=' + str(total[0]))
                    async with lock:
                        log.append("b41" + '+L')
                        await asyncio.sleep(0)
                        log.append("b41" + '-L')
            finally:
                log.append("b4" + ' fin')
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b())]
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
