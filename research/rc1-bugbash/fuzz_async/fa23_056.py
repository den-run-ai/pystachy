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
            log.append("a1")
            try:
                await asyncio.sleep(0)
                raise ValueError("a2")
            except ValueError as e:
                log.append('caught ' + str(e))
            log.append("a3")
            await asyncio.sleep(0)
            try:
                await asyncio.sleep(0)
                raise ValueError("a5")
            except ValueError as e:
                log.append('caught ' + str(e))
            log.append("a6")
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
            await asyncio.sleep(0)
            try:
                    q.put_nowait("b20")
                    await asyncio.sleep(0)
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("b21")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("b2" + ' fin')
            total[0] += 4
            await asyncio.sleep(0)
            log.append("b3" + '=' + str(total[0]))
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            log.append('b cancelled')
            return 'b swallowed'
        return 'b done'

    async def task_c() -> str:
        try:
            await ev.wait()
            log.append("c0" + ' saw ev')
            try:
                    async with lock:
                        log.append("c10" + '+L')
                        await asyncio.sleep(0)
                        log.append("c10" + '-L')
                    await asyncio.sleep(0)
            finally:
                log.append("c1" + ' fin')
            r = await helper("c2", 2)
            log.append(r)
            log.append("c3")
        except asyncio.CancelledError:
            log.append('c cancelled')
            raise
        return 'c done'

    async def task_d() -> str:
        try:
            log.append("d0")
            try:
                    q.put_nowait("d10")
                    await asyncio.sleep(0)
                    q.put_nowait("d11")
                    await asyncio.sleep(0)
            finally:
                log.append("d1" + ' fin')
            async with lock:
                log.append("d2" + '+L')
                await asyncio.sleep(0)
                log.append("d2" + '-L')
        except asyncio.CancelledError:
            log.append('d cancelled')
            return 'd swallowed'
        return 'd done'

    tasks = [asyncio.create_task(task_a()), asyncio.create_task(task_b()), asyncio.create_task(task_c()), asyncio.create_task(task_d())]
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
