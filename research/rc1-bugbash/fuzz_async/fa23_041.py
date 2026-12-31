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
            total[0] += 1
            await asyncio.sleep(0)
            log.append("a0" + '=' + str(total[0]))
            total[0] += 2
            await asyncio.sleep(0)
            log.append("a1" + '=' + str(total[0]))
            await asyncio.sleep(0)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("a3" + ' timeout')
            await asyncio.sleep(0)
            q.put_nowait("a5")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            total[0] += 1
            await asyncio.sleep(0)
            log.append("b0" + '=' + str(total[0]))
            log.append("b1")
            await asyncio.sleep(0)
            log.append("b3")
            try:
                await asyncio.sleep(0)
                raise ValueError("b4")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                await asyncio.sleep(0)
                raise ValueError("b5")
            except ValueError as e:
                log.append('caught ' + str(e))
            async with sem:
                log.append("b6" + '+S')
                await asyncio.sleep(0)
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
            r = await helper("c2", 1)
            log.append(r)
            await ev.wait()
            log.append("c3" + ' saw ev')
            q.put_nowait("c4")
            await asyncio.sleep(0)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("c5" + ' timeout')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("c6" + ' timeout')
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
