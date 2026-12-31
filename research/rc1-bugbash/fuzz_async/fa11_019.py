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
                await asyncio.sleep(0)
                raise ValueError("a0")
            except ValueError as e:
                log.append('caught ' + str(e))
            r = await helper("a1", 1)
            log.append(r)
            await asyncio.sleep(0)
            await ev.wait()
            log.append("a3" + ' saw ev')
            async with sem:
                log.append("a4" + '+S')
                await asyncio.sleep(0)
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
            try:
                await asyncio.sleep(0)
                raise ValueError("b1")
            except ValueError as e:
                log.append('caught ' + str(e))
            async with sem:
                log.append("b2" + '+S')
                await asyncio.sleep(0)
            r = await helper("b3", 2)
            log.append(r)
            try:
                await asyncio.sleep(0)
                raise ValueError("b4")
            except ValueError as e:
                log.append('caught ' + str(e))
            r = await helper("b5", 0)
            log.append(r)
            r = await helper("b6", 2)
            log.append(r)
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    async def task_c() -> str:
        try:
            try:
                await asyncio.sleep(0)
                raise ValueError("c0")
            except ValueError as e:
                log.append('caught ' + str(e))
            async with sem:
                log.append("c1" + '+S')
                await asyncio.sleep(0)
            total[0] += 3
            await asyncio.sleep(0)
            log.append("c2" + '=' + str(total[0]))
            async with lock:
                log.append("c3" + '+L')
                await asyncio.sleep(0)
                log.append("c3" + '-L')
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    async def task_d() -> str:
        try:
            try:
                await asyncio.sleep(0)
                raise ValueError("d0")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                await asyncio.sleep(0)
                raise ValueError("d1")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                await asyncio.sleep(0)
                raise ValueError("d2")
            except ValueError as e:
                log.append('caught ' + str(e))
            log.append("d3")
            async with lock:
                log.append("d4" + '+L')
                await asyncio.sleep(0)
                log.append("d4" + '-L')
        except asyncio.CancelledError:
            log.append('d cancelled')
            return 'd swallowed'
        return 'd done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c()), asyncio.create_task(task_d())]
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
