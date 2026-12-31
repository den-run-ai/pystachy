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
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("a0")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    await asyncio.sleep(0)
            finally:
                log.append("a0" + ' fin')
            r = await helper("a1", 2)
            log.append(r)
            async with sem:
                log.append("a2" + '+S')
                await asyncio.sleep(0)
            await ev.wait()
            log.append("a3" + ' saw ev')
            try:
                    log.append("a40")
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("a41")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("a4" + ' fin')
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            log.append("b0")
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("b1" + ' timeout')
            await asyncio.sleep(0)
            await ev.wait()
            log.append("b3" + ' saw ev')
            async with sem:
                log.append("b4" + '+S')
                await asyncio.sleep(0)
            await ev.wait()
            log.append("b5" + ' saw ev')
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            await ev.wait()
            log.append("c0" + ' saw ev')
            await ev.wait()
            log.append("c1" + ' saw ev')
            total[0] += 3
            await asyncio.sleep(0)
            log.append("c2" + '=' + str(total[0]))
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c())]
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
