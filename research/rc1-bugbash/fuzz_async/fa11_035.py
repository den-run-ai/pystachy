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
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("a2" + ' timeout')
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
            try:
                await asyncio.sleep(0)
                raise ValueError("b2")
            except ValueError as e:
                log.append('caught ' + str(e))
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            try:
                    log.append("c0")
                    q.put_nowait("c1")
                    await asyncio.sleep(0)
            finally:
                log.append("c0" + ' fin')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("c1" + ' timeout')
            try:
                    q.put_nowait("c20")
                    await asyncio.sleep(0)
                    log.append("c21")
            finally:
                log.append("c2" + ' fin')
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("c3" + ' timeout')
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c())]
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
