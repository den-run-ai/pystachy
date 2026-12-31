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
            q.put_nowait("a1")
            await asyncio.sleep(0)
            try:
                    log.append("a20")
                    await asyncio.sleep(0)
            finally:
                log.append("a2" + ' fin')
            q.put_nowait("a3")
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('a cancelled')
            return 'a swallowed'
        return 'a done'

    async def task_b() -> str:
        try:
            await asyncio.sleep(0)
            q.put_nowait("b1")
            await asyncio.sleep(0)
            q.put_nowait("b2")
            await asyncio.sleep(0)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0)
            except TimeoutError:
                log.append("b3" + ' timeout')
            r = await helper("b4", 1)
            log.append(r)
            async with lock:
                log.append("b5" + '+L')
                await asyncio.sleep(0)
                log.append("b5" + '-L')
            try:
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("b60")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("b61")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("b6" + ' fin')
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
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
