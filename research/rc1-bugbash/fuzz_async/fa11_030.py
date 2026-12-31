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
            total[0] += 2
            await asyncio.sleep(0)
            log.append("a1" + '=' + str(total[0]))
            try:
                    await asyncio.sleep(0)
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("a21")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("a2" + ' fin')
            total[0] += 4
            await asyncio.sleep(0)
            log.append("a3" + '=' + str(total[0]))
            log.append("a4")
            r = await helper("a5", 0)
            log.append(r)
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("b0" + ' timeout')
            async with sem:
                log.append("b1" + '+S')
                await asyncio.sleep(0)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("b2" + ' timeout')
            q.put_nowait("b3")
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            log.append("b5")
            q.put_nowait("b6")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b())]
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
