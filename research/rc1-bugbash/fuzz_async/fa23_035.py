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
            q.put_nowait("a0")
            await asyncio.sleep(0)
            log.append("a1")
            try:
                await asyncio.sleep(0)
                raise ValueError("a2")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                    await asyncio.sleep(0)
                    log.append("a31")
            finally:
                log.append("a3" + ' fin')
            async with sem:
                log.append("a4" + '+S')
                await asyncio.sleep(0)
            try:
                    q.put_nowait("a50")
                    await asyncio.sleep(0)
                    async with lock:
                        log.append("a51" + '+L')
                        await asyncio.sleep(0)
                        log.append("a51" + '-L')
            finally:
                log.append("a5" + ' fin')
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
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("b1" + ' timeout')
            q.put_nowait("b2")
            await asyncio.sleep(0)
            log.append("b3")
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("b4" + ' timeout')
            try:
                await asyncio.sleep(0)
                raise ValueError("b5")
            except ValueError as e:
                log.append('caught ' + str(e))
            await ev.wait()
            log.append("b6" + ' saw ev')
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
