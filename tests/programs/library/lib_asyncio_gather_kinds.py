# gather() of awaitables of different kinds that give one type: a task beside a coroutine, a
# shield beside one, the same task or coroutine given twice, a gathering inside another, as
# CPython's gather() takes them: made futures in the arguments' order, each object once, the
# results in the list in order, the first error raised while the other children go on, and the
# children cancelled with the outer future.
import asyncio


async def work(n: int, log: list[str]) -> int:
    log.append(f"start {n}")
    await asyncio.sleep(0)
    log.append(f"end {n}")
    return n * 10


async def pair(n: int, log: list[str]) -> list[int]:
    log.append(f"pair {n}")
    await asyncio.sleep(0)
    return [n, n + 1]


async def fail(n: int, log: list[str]) -> int:
    log.append(f"fail {n}")
    await asyncio.sleep(0)
    raise ValueError(f"bad {n}")


async def slow(n: int, log: list[str]) -> int:
    try:
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        log.append(f"slow {n} done")
        return n
    except asyncio.CancelledError:
        log.append(f"slow {n} cancelled")
        raise


async def main() -> None:
    log: list[str] = []
    t = asyncio.create_task(work(1, log))
    r = await asyncio.gather(work(2, log), t, work(3, log))
    print(r, type(r) is list, log)
    r.append(0)
    print(r)

    log.clear()
    print(await asyncio.gather(asyncio.shield(work(4, log)), work(5, log)), log)
    print(await asyncio.gather(asyncio.shield(work(20, log)), asyncio.shield(work(21, log))))

    log.clear()
    t = asyncio.create_task(work(6, log))
    c = work(7, log)
    print(await asyncio.gather(t, c, t, c), log)

    log.clear()
    done = asyncio.create_task(work(8, log))
    await done
    print(await asyncio.gather(work(9, log), done), log)

    log.clear()
    print(await asyncio.gather(asyncio.gather(work(10, log), work(11, log)), pair(12, log)), log)
    print(await asyncio.gather(asyncio.gather(work(13, log)), asyncio.gather(work(14, log))))

    log.clear()
    s = asyncio.create_task(slow(15, log))
    try:
        await asyncio.gather(fail(16, log), s, work(17, log))
    except ValueError as e:
        print("first error:", e, s.done())
    await s
    print(s.result(), log)

    log.clear()
    s = asyncio.create_task(slow(18, log))
    g = asyncio.gather(work(19, log), s)
    await asyncio.sleep(0)
    print("cancel:", g.cancel())
    try:
        await g
    except asyncio.CancelledError:
        print("gather cancelled", s.cancelled(), log)


asyncio.run(main())
