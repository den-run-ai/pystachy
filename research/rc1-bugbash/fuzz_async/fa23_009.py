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
            async with lock:
                log.append("a0" + '+L')
                await asyncio.sleep(0)
                log.append("a0" + '-L')
            await asyncio.sleep(0)
            log.append("a2")
            async with lock:
                log.append("a3" + '+L')
                await asyncio.sleep(0)
                log.append("a3" + '-L')
            await asyncio.sleep(0)
            async with lock:
                log.append("a5" + '+L')
                await asyncio.sleep(0)
                log.append("a5" + '-L')
            try:
                    total[0] += 61
                    await asyncio.sleep(0)
                    log.append("a60" + '=' + str(total[0]))
                    log.append("a61")
            finally:
                log.append("a6" + ' fin')
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("b0" + ' timeout')
            q.put_nowait("b1")
            await asyncio.sleep(0)
            try:
                    await asyncio.sleep(0)
                    await asyncio.sleep(0)
            finally:
                log.append("b2" + ' fin')
            try:
                    q.put_nowait("b30")
                    await asyncio.sleep(0)
                    await asyncio.sleep(0)
            finally:
                log.append("b3" + ' fin')
            total[0] += 5
            await asyncio.sleep(0)
            log.append("b4" + '=' + str(total[0]))
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            log.append("c0")
            async with lock:
                log.append("c1" + '+L')
                await asyncio.sleep(0)
                log.append("c1" + '-L')
            try:
                await asyncio.sleep(0)
                raise ValueError("c2")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                await asyncio.sleep(0)
                raise ValueError("c3")
            except ValueError as e:
                log.append('caught ' + str(e))
            await ev.wait()
            log.append("c4" + ' saw ev')
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    async def task_d() -> str:
        try:
            try:
                await asyncio.sleep(0)
                raise ValueError("d0")
            except ValueError as e:
                log.append('caught ' + str(e))
            r = await helper("d1", 2)
            log.append(r)
            await ev.wait()
            log.append("d2" + ' saw ev')
            async with sem:
                log.append("d3" + '+S')
                await asyncio.sleep(0)
            total[0] += 5
            await asyncio.sleep(0)
            log.append("d4" + '=' + str(total[0]))
            r = await helper("d5", 2)
            log.append(r)
            try:
                await asyncio.sleep(0)
                raise ValueError("d6")
            except ValueError as e:
                log.append('caught ' + str(e))
        except asyncio.CancelledError:
            log.append('d cancelled')
            return 'd swallowed'
        return 'd done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c()), asyncio.create_task(task_d())]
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
