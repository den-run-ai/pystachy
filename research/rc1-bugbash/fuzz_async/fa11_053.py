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
            r = await helper("a0", 0)
            log.append(r)
            try:
                    log.append("a10")
                    await asyncio.sleep(0)
            finally:
                log.append("a1" + ' fin')
            try:
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("a20")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    log.append("a21")
            finally:
                log.append("a2" + ' fin')
            async with sem:
                log.append("a3" + '+S')
                await asyncio.sleep(0)
            try:
                await asyncio.wait_for(asyncio.sleep(5), 0.001)
            except TimeoutError:
                log.append("a4" + ' timeout')
            r = await helper("a5", 1)
            log.append(r)
            try:
                await asyncio.sleep(0)
                raise ValueError("a6")
            except ValueError as e:
                log.append('caught ' + str(e))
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
                    q.put_nowait("b10")
                    await asyncio.sleep(0)
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("b11")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("b1" + ' fin')
            q.put_nowait("b2")
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            try:
                await asyncio.sleep(0)
                raise ValueError("b4")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                    total[0] += 51
                    await asyncio.sleep(0)
                    log.append("b50" + '=' + str(total[0]))
                    await asyncio.sleep(0)
            finally:
                log.append("b5" + ' fin')
            try:
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("b60")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    log.append("b61")
            finally:
                log.append("b6" + ' fin')
        except asyncio.CancelledError:
            log.append('b cancelled')
            raise
        return 'b done'

    async def task_c() -> str:
        try:
            await asyncio.sleep(0)
            try:
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("c10")
                    except ValueError as e:
                        log.append('caught ' + str(e))
                    try:
                        await asyncio.sleep(0)
                        raise ValueError("c11")
                    except ValueError as e:
                        log.append('caught ' + str(e))
            finally:
                log.append("c1" + ' fin')
            r = await helper("c2", 1)
            log.append(r)
            q.put_nowait("c3")
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            log.append("c5")
            log.append("c6")
        except asyncio.CancelledError:
            log.append('c cancelled')
            return 'c swallowed'
        return 'c done'

    async def task_d() -> str:
        try:
            async with sem:
                log.append("d0" + '+S')
                await asyncio.sleep(0)
            r = await helper("d1", 2)
            log.append(r)
            try:
                await asyncio.sleep(0)
                raise ValueError("d2")
            except ValueError as e:
                log.append('caught ' + str(e))
            try:
                    log.append("d30")
                    await asyncio.sleep(0)
            finally:
                log.append("d3" + ' fin')
            q.put_nowait("d4")
            await asyncio.sleep(0)
            await ev.wait()
            log.append("d5" + ' saw ev')
            await asyncio.sleep(0)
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
