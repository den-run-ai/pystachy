# pystachy: python-int
# A promoting int that a coroutine returns keeps its size through a direct await. A task's result
# crosses asyncio's Task, a class template of lib/ that keeps 64-bit ints
# (docs/python-int.md#libraries-and-generic-classes): past 64 bits, await of the task, its
# result() and await of gather() raise OverflowError, where CPython gives the number
# (lib/compatibility.md#asyncio)
import asyncio


async def big() -> int:
    await asyncio.sleep(0)
    return 10**30


async def small() -> int:
    await asyncio.sleep(0)
    return 10**12


async def main() -> None:
    print("await", (await big()) == 10**30)
    s = asyncio.create_task(small())
    print("small task", (await s) == 10**12, s.result() == 10**12)
    t = asyncio.create_task(big())
    try:
        print("task", (await t) == 10**30)
    except OverflowError as e:
        print("task OverflowError:", e)
    try:
        print("result", t.result() == 10**30)
    except OverflowError as e:
        print("result OverflowError:", e)
    try:
        rs = await asyncio.gather(big(), small())
        print("gather", rs[0] == 10**30)
    except OverflowError as e:
        print("gather OverflowError:", e)


asyncio.run(main())
