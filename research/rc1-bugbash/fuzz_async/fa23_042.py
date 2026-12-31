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
            try:
                    async with lock:
                        log.append("a10" + '+L')
                        await asyncio.sleep(0)
                        log.append("a10" + '-L')
                    async with lock:
                        log.append("a11" + '+L')
                        await asyncio.sleep(0)
                        log.append("a11" + '-L')
            finally:
                log.append("a1" + ' fin')
            try:
                await asyncio.sleep(0)
                raise ValueError("a2")
            except ValueError as e:
                log.append('caught ' + str(e))
            log.append("a3")
        except asyncio.CancelledError:
            log.append('a cancelled')
            raise
        return 'a done'

    async def task_b() -> str:
        try:
            await asyncio.sleep(0)
            async with lock:
                log.append("b1" + '+L')
                await asyncio.sleep(0)
                log.append("b1" + '-L')
            await ev.wait()
            log.append("b2" + ' saw ev')
            try:
                    async with lock:
                        log.append("b30" + '+L')
                        await asyncio.sleep(0)
                        log.append("b30" + '-L')
                    total[0] += 32
                    await asyncio.sleep(0)
                    log.append("b31" + '=' + str(total[0]))
            finally:
                log.append("b3" + ' fin')
            try:
                    log.append("b40")
                    log.append("b41")
            finally:
                log.append("b4" + ' fin')
            await ev.wait()
            log.append("b5" + ' saw ev')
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
