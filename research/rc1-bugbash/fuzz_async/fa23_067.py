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
            r = await helper("a0", 2)
            log.append(r)
            async with sem:
                log.append("a1" + '+S')
                await asyncio.sleep(0)
            log.append("a2")
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("a3" + ' timeout')
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            try:
                await asyncio.sleep(0)
                raise ValueError("b0")
            except ValueError as e:
                log.append('caught ' + str(e))
            async with lock:
                log.append("b1" + '+L')
                await asyncio.sleep(0)
                log.append("b1" + '-L')
            try:
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("b20")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    q.put_nowait("b21")
                    await asyncio.sleep(0)
            finally:
                log.append("b2" + ' fin')
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    async def task_c() -> str:
        try:
            try:
                    await asyncio.sleep(0)
                    q.put_nowait("c1")
                    await asyncio.sleep(0)
            finally:
                log.append("c0" + ' fin')
            q.put_nowait("c1")
            await asyncio.sleep(0)
            try:
                await asyncio.sleep(0)
                raise ValueError("c2")
            except ValueError as e:
                log.append('caught ' + str(e))
            async with lock:
                log.append("c3" + '+L')
                await asyncio.sleep(0)
                log.append("c3" + '-L')
            await ev.wait()
            log.append("c4" + ' saw ev')
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    async def task_d() -> str:
        try:
            r = await helper("d0", 1)
            log.append(r)
            total[0] += 2
            await asyncio.sleep(0)
            log.append("d1" + '=' + str(total[0]))
            try:
                    async with lock:
                        log.append("d20" + '+L')
                        await asyncio.sleep(0)
                        log.append("d20" + '-L')
                    q.put_nowait("d21")
                    await asyncio.sleep(0)
            finally:
                log.append("d2" + ' fin')
            total[0] += 4
            await asyncio.sleep(0)
            log.append("d3" + '=' + str(total[0]))
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("d4" + ' timeout')
            r = await helper("d5", 2)
            log.append(r)
        except asyncio.CancelledError:
            log.append('d cancelled')
            raise
        return 'd done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c()), asyncio.create_task(task_d())]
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
