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
            log.append("a0")
            try:
                    q.put_nowait("a10")
                    await asyncio.sleep(0)
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("a11")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("a1" + ' fin')
            r = await helper("a2", 0)
            log.append(r)
            log.append("a3")
            await ev.wait()
            log.append("a4" + ' saw ev')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("a5" + ' timeout')
            async with sem:
                log.append("a6" + '+S')
                await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            log.append("b0")
            try:
                    await asyncio.sleep(0)
                    q.put_nowait("b11")
                    await asyncio.sleep(0)
            finally:
                log.append("b1" + ' fin')
            try:
                    log.append("b20")
                    q.put_nowait("b21")
                    await asyncio.sleep(0)
            finally:
                log.append("b2" + ' fin')
            async with sem:
                log.append("b3" + '+S')
                await asyncio.sleep(0)
            try:
                await asyncio.sleep(0)
                raise ValueError("b4")
            except ValueError as e:
                log.append('caught ' + str(e))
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
