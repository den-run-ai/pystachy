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
            async with sem:
                log.append("a1" + '+S')
                await asyncio.sleep(0)
            total[0] += 3
            await asyncio.sleep(0)
            log.append("a2" + '=' + str(total[0]))
            try:
                    total[0] += 31
                    await asyncio.sleep(0)
                    log.append("a30" + '=' + str(total[0]))
                    async with lock:
                        log.append("a31" + '+L')
                        await asyncio.sleep(0)
                        log.append("a31" + '-L')
            finally:
                log.append("a3" + ' fin')
            total[0] += 5
            await asyncio.sleep(0)
            log.append("a4" + '=' + str(total[0]))
            total[0] += 6
            await asyncio.sleep(0)
            log.append("a5" + '=' + str(total[0]))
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
            r = await helper("b1", 0)
            log.append(r)
            r = await helper("b2", 0)
            log.append(r)
            total[0] += 4
            await asyncio.sleep(0)
            log.append("b3" + '=' + str(total[0]))
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            try:
                await asyncio.sleep(0)
                raise ValueError("c0")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                await asyncio.sleep(0)
                raise ValueError("c1")
            except ValueError as e:
                log.append('caught ' + str(e))
            log.append("c2")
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
