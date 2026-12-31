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
            log.append("a1")
            try:
                await asyncio.sleep(0)
                raise ValueError("a2")
            except ValueError as e:
                log.append('caught ' + str(e))
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            await asyncio.sleep(0)
            try:
                    async with lock:
                        log.append("b10" + '+L')
                        await asyncio.sleep(0)
                        log.append("b10" + '-L')
                    async with lock:
                        log.append("b11" + '+L')
                        await asyncio.sleep(0)
                        log.append("b11" + '-L')
            finally:
                log.append("b1" + ' fin')
            try:
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("b20")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    log.append("b21")
            finally:
                log.append("b2" + ' fin')
            try:
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("b30")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    q.put_nowait("b31")
                    await asyncio.sleep(0)
            finally:
                log.append("b3" + ' fin')
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            async with lock:
                log.append("c0" + '+L')
                await asyncio.sleep(0)
                log.append("c0" + '-L')
            async with sem:
                log.append("c1" + '+S')
                await asyncio.sleep(0)
            async with lock:
                log.append("c2" + '+L')
                await asyncio.sleep(0)
                log.append("c2" + '-L')
            q.put_nowait("c3")
            await asyncio.sleep(0)
            try:
                await asyncio.sleep(0)
                raise ValueError("c4")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                    log.append("c50")
                    total[0] += 52
                    await asyncio.sleep(0)
                    log.append("c51" + '=' + str(total[0]))
            finally:
                log.append("c5" + ' fin')
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c())]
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
