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
            await ev.wait()
            log.append("a1" + ' saw ev')
            log.append("a2")
            await asyncio.sleep(0)
            q.put_nowait("a4")
            await asyncio.sleep(0)
            total[0] += 6
            await asyncio.sleep(0)
            log.append("a5" + '=' + str(total[0]))
            q.put_nowait("a6")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            async with lock:
                log.append("b0" + '+L')
                await asyncio.sleep(0)
                log.append("b0" + '-L')
            q.put_nowait("b1")
            await asyncio.sleep(0)
            r = await helper("b2", 1)
            log.append(r)
            try:
                    total[0] += 31
                    await asyncio.sleep(0)
                    log.append("b30" + '=' + str(total[0]))
                    total[0] += 32
                    await asyncio.sleep(0)
                    log.append("b31" + '=' + str(total[0]))
            finally:
                log.append("b3" + ' fin')
            try:
                await asyncio.sleep(0)
                raise ValueError("b4")
            except ValueError as e:
                log.append('caught ' + str(e))
            q.put_nowait("b5")
            await asyncio.sleep(0)
            log.append("b6")
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b())]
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
