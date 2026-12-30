# asyncio.shield(): of a coroutine and of a task, an exception through it, the task cancelled
# (the shield is too), a finished task, wait_for() of a shield, whose timeout leaves the task
# running, and a cancelled caller, whose shielded task finishes.
import asyncio


async def steps(n: int, fail: bool) -> int:
    for _ in range(n):
        await asyncio.sleep(0)
    if fail:
        raise ValueError(f"failed after {n}")
    return n * 10


async def slow() -> str:
    await asyncio.sleep(0.05)
    return "slow done"


async def first() -> None:
    print("coroutine", await asyncio.shield(steps(2, False)))
    try:
        await asyncio.shield(steps(1, True))
    except ValueError as e:
        print("exception", e)
    t = asyncio.create_task(steps(3, False))
    s = asyncio.shield(t)
    t.cancel()
    try:
        await s
    except asyncio.CancelledError:
        print("inner cancelled", t.cancelled(), s.cancelled())
    d = asyncio.create_task(steps(0, False))
    await d
    print("done task", await asyncio.shield(d))
    w = asyncio.create_task(slow())
    try:
        await asyncio.wait_for(asyncio.shield(w), timeout=0.01)
    except TimeoutError:
        print("timed out, inner still running", not w.done())
    print(await w)



async def important(log: list[str]) -> str:
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    log.append("important finished")
    return "saved"


async def caller(t: "asyncio.Task[str]") -> str:
    return await asyncio.shield(t)


async def second() -> None:
    log: list[str] = []
    inner = asyncio.create_task(important(log))
    outer = asyncio.create_task(caller(inner))
    await asyncio.sleep(0)
    outer.cancel()
    try:
        await outer
    except asyncio.CancelledError:
        log.append("caller cancelled")
    print(await inner, log)



async def main() -> None:
    await first()
    await second()


asyncio.run(main())
