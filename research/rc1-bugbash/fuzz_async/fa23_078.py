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
            log.append("a1")
            async with sem:
                log.append("a2" + '+S')
                await asyncio.sleep(0)
            async with sem:
                log.append("a3" + '+S')
                await asyncio.sleep(0)
            await ev.wait()
            log.append("a4" + ' saw ev')
            await asyncio.sleep(0)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("a6" + ' timeout')
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            async with lock:
                log.append("b0" + '+L')
                await asyncio.sleep(0)
                log.append("b0" + '-L')
            async with sem:
                log.append("b1" + '+S')
                await asyncio.sleep(0)
            try:
                await asyncio.sleep(0)
                raise ValueError("b2")
            except ValueError as e:
                log.append('caught ' + str(e))
            log.append("b3")
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("b4" + ' timeout')
            async with sem:
                log.append("b5" + '+S')
                await asyncio.sleep(0)
            log.append("b6")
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
            try:
                    async with lock:
                        log.append("c10" + '+L')
                        await asyncio.sleep(0)
                        log.append("c10" + '-L')
                    await asyncio.sleep(0)
            finally:
                log.append("c1" + ' fin')
            try:
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("c20")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    log.append("c21")
            finally:
                log.append("c2" + ' fin')
            await asyncio.sleep(0)
            try:
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("c40")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("c41")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("c4" + ' fin')
            async with sem:
                log.append("c5" + '+S')
                await asyncio.sleep(0)
            log.append("c6")
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    async def task_d() -> str:
        try:
            q.put_nowait("d0")
            await asyncio.sleep(0)
            q.put_nowait("d1")
            await asyncio.sleep(0)
            try:
                    q.put_nowait("d20")
                    await asyncio.sleep(0)
                    await asyncio.sleep(0)
            finally:
                log.append("d2" + ' fin')
            total[0] += 4
            await asyncio.sleep(0)
            log.append("d3" + '=' + str(total[0]))
        except asyncio.CancelledError:
            log.append('d cancelled')
            raise
        return 'd done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c()), asyncio.create_task(task_d())]
    tasks[3].cancel()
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
