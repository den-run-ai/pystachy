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
            await ev.wait()
            log.append("a0" + ' saw ev')
            try:
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("a10")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    q.put_nowait("a11")
                    await asyncio.sleep(0)
            finally:
                log.append("a1" + ' fin')
            await ev.wait()
            log.append("a2" + ' saw ev')
            q.put_nowait("a3")
            await asyncio.sleep(0)
            async with lock:
                log.append("a4" + '+L')
                await asyncio.sleep(0)
                log.append("a4" + '-L')
            await ev.wait()
            log.append("a5" + ' saw ev')
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            log.append("b0")
            try:
                    total[0] += 11
                    await asyncio.sleep(0)
                    log.append("b10" + '=' + str(total[0]))
                    await asyncio.sleep(0)
            finally:
                log.append("b1" + ' fin')
            await asyncio.sleep(0)
            q.put_nowait("b3")
            await asyncio.sleep(0)
            try:
                    log.append("b40")
                    await asyncio.sleep(0)
            finally:
                log.append("b4" + ' fin')
            await ev.wait()
            log.append("b5" + ' saw ev')
            async with lock:
                log.append("b6" + '+L')
                await asyncio.sleep(0)
                log.append("b6" + '-L')
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b())]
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
