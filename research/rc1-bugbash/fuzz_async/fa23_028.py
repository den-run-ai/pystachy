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
            async with sem:
                log.append("a0" + '+S')
                await asyncio.sleep(0)
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            log.append("a3")
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            async with sem:
                log.append("b0" + '+S')
                await asyncio.sleep(0)
            try:
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("b10")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    total[0] += 12
                    await asyncio.sleep(0)
                    log.append("b11" + '=' + str(total[0]))
            finally:
                log.append("b1" + ' fin')
            await ev.wait()
            log.append("b2" + ' saw ev')
            try:
                await asyncio.sleep(0)
                raise ValueError("b3")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                    await asyncio.sleep(0)
                    q.put_nowait("b41")
                    await asyncio.sleep(0)
            finally:
                log.append("b4" + ' fin')
            async with lock:
                log.append("b5" + '+L')
                await asyncio.sleep(0)
                log.append("b5" + '-L')
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            log.append("c0")
            r = await helper("c1", 0)
            log.append(r)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("c2" + ' timeout')
            try:
                    total[0] += 31
                    await asyncio.sleep(0)
                    log.append("c30" + '=' + str(total[0]))
                    await asyncio.sleep(0)
            finally:
                log.append("c3" + ' fin')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("c4" + ' timeout')
            q.put_nowait("c5")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c())]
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
