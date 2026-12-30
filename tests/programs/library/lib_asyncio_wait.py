# asyncio.wait() of tasks: ALL_COMPLETED, FIRST_COMPLETED (the others pending, then waited for),
# FIRST_EXCEPTION, a timeout that leaves the tasks pending, then cancelled; a task given twice;
# an empty list and an invalid return_when, ValueError. The sets' order is not printed.
import asyncio


async def steps(n: int, fail: bool) -> int:
    for _ in range(n):
        await asyncio.sleep(0)
    if fail:
        raise ValueError(f"failed after {n}")
    return n


async def slow(n: int) -> int:
    await asyncio.sleep(10)
    return n


async def main() -> None:
    ts = [asyncio.create_task(steps(i, False)) for i in range(1, 4)]
    done, pending = await asyncio.wait(ts)
    print("all", sorted(t.result() for t in done), len(pending))

    ts = [asyncio.create_task(steps(i, False)) for i in range(1, 4)]
    done, pending = await asyncio.wait(ts, return_when=asyncio.FIRST_COMPLETED)
    print("first", sorted(t.result() for t in done), len(pending), ts[0] in done, ts[2] in pending)
    done, pending = await asyncio.wait(pending)
    print("rest", sorted(t.result() for t in done), len(pending))

    ts = [asyncio.create_task(steps(i, i == 2)) for i in range(1, 5)]
    done, pending = await asyncio.wait(ts, return_when=asyncio.FIRST_EXCEPTION)
    print("exception", len(done), len(pending), ts[1] in done)
    exc = ts[1].exception()
    print(type(exc).__name__, exc)
    await asyncio.wait(pending)

    ss = [asyncio.create_task(slow(i)) for i in range(2)]
    done, pending = await asyncio.wait(ss, timeout=0.01)
    print("timeout", len(done), len(pending))
    for t in pending:
        t.cancel()
    done, pending = await asyncio.wait(ss)
    print("cancelled", all(t.cancelled() for t in done), len(pending))

    t = asyncio.create_task(steps(1, False))
    done, pending = await asyncio.wait([t, t])
    print("twice", len(done), t in done)

    try:
        await asyncio.wait([t][:0])
    except ValueError as e:
        print("ValueError:", e)
    try:
        await asyncio.wait([t], return_when="SOMETIMES")
    except ValueError as e:
        print("ValueError:", e)


asyncio.run(main())
