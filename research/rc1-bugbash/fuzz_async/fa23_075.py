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
            await asyncio.sleep(0)
            log.append("a1")
            try:
                await asyncio.sleep(0)
                raise ValueError("a2")
            except ValueError as e:
                log.append('caught ' + str(e))
            total[0] += 4
            await asyncio.sleep(0)
            log.append("a3" + '=' + str(total[0]))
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
            r = await helper("b1", 2)
            log.append(r)
            r = await helper("b2", 2)
            log.append(r)
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            r = await helper("c0", 1)
            log.append(r)
            try:
                await asyncio.sleep(0)
                raise ValueError("c1")
            except ValueError as e:
                log.append('caught ' + str(e))
            q.put_nowait("c2")
            await asyncio.sleep(0)
            try:
                await asyncio.sleep(0)
                raise ValueError("c3")
            except ValueError as e:
                log.append('caught ' + str(e))
            await asyncio.sleep(0)
            q.put_nowait("c5")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    async def task_d() -> str:
        try:
            log.append("d0")
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("d1" + ' timeout')
            await ev.wait()
            log.append("d2" + ' saw ev')
            await ev.wait()
            log.append("d3" + ' saw ev')
            try:
                    total[0] += 41
                    await asyncio.sleep(0)
                    log.append("d40" + '=' + str(total[0]))
                    await asyncio.sleep(0)
            finally:
                log.append("d4" + ' fin')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("d5" + ' timeout')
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
