# asyncio.Condition: wait_for() of a predicate, notify() and notify_all() under the lock, and
# notify() without it; asyncio.Barrier: three parties pass together, and abort() breaks it.
import asyncio

items: list[int] = []


async def consume(cond: asyncio.Condition, name: str) -> int:
    async with cond:
        await cond.wait_for(lambda: len(items) > 0)
        v = items.pop(0)
        print(name, "took", v)
        return v


async def produce(cond: asyncio.Condition) -> None:
    for i in range(2):
        await asyncio.sleep(0)
        async with cond:
            items.append(i)
            cond.notify()


async def party(b: asyncio.Barrier, name: str) -> int:
    print(name, "arrives")
    i = await b.wait()
    print(name, "passes")
    return i


async def main() -> None:
    cond = asyncio.Condition()
    a = asyncio.create_task(consume(cond, "a"))
    b = asyncio.create_task(consume(cond, "b"))
    await produce(cond)
    print(sorted([await a, await b]))
    async with cond:
        cond.notify_all()
    try:
        cond.notify()
    except RuntimeError as e:
        print(e)
    bar = asyncio.Barrier(3)
    print(bar.parties, bar.n_waiting, bar.broken)
    idx = await asyncio.gather(party(bar, "x"), party(bar, "y"), party(bar, "z"))
    print(sorted(idx))
    await bar.abort()
    try:
        await bar.wait()
    except asyncio.BrokenBarrierError as e:
        print("broken:", e, bar.broken)


asyncio.run(main())
