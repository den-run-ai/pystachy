# asyncio.as_completed(): an exception through await of what it gives, an empty list, a timeout
# in plain and in async iteration (TimeoutError for each future left), and a task given twice.
import asyncio


async def steps(n: int, fail: bool) -> int:
    for _ in range(n):
        await asyncio.sleep(0)
    if fail:
        raise ValueError(f"failed after {n}")
    return n * 10


async def after(n: int, delay: float) -> int:
    await asyncio.sleep(delay)
    return n


async def main() -> None:
    for c in asyncio.as_completed([steps(3, False), steps(1, True), steps(2, False)]):
        try:
            print("result", await c)
        except ValueError as e:
            print("raised", e)

    none = [steps(1, False) for _ in range(0)]
    print("empty", len([c for c in asyncio.as_completed(none)]))

    ts = [asyncio.create_task(after(i, 10.0 if i < 2 else 0.0)) for i in range(3)]
    for c in asyncio.as_completed(ts, timeout=0.01):
        try:
            print("got", await c)
        except TimeoutError:
            print("timed out")
    for t in ts:
        t.cancel()
    await asyncio.wait(ts)

    ts = [asyncio.create_task(after(i, 10.0 if i == 0 else 0.0)) for i in range(2)]
    try:
        async for t in asyncio.as_completed(ts, timeout=0.01):
            print("async got", t.result())
    except TimeoutError:
        print("async timed out")
    ts[0].cancel()
    await asyncio.wait(ts)

    t = asyncio.create_task(steps(1, False))
    print("twice", [await c for c in asyncio.as_completed([t, t])])


asyncio.run(main())
