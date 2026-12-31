# Where async for leaves an async generator suspended at a yield (break, return, an exception
# from the body, the cancellation of the task), the generator and what only its frame holds are
# released once the event loop has run (CPython closes it through the loop's hooks; here the loop
# drops it as it is left), also an async generator that iterates another. Each check runs once the
# coroutine that left the loop has returned: the collector is conservative, and that coroutine's
# own frame may still hold a stale word that points at the generator's
# (docs/language/compatibility.md#memory-and-resource-lifetime).
import asyncio
import gc
import weakref


class Held:
    def __init__(self) -> None:
        self.given = 0


refs: list[weakref.ref[Held]] = []


async def items(n: int):
    held = Held()
    refs.append(weakref.ref(held))
    for i in range(n):
        await asyncio.sleep(0)
        yield i
        held.given += 1


async def released() -> bool:
    for _ in range(6):
        await asyncio.sleep(0)
    gc.collect()
    return refs[-1]() is None


async def outer_items(n: int):
    held = Held()
    refs.append(weakref.ref(held))
    async for x in items(n):
        yield x
        held.given += 1


async def left_nested() -> None:
    async for x in outer_items(5):
        if x == 1:
            break


async def left_by_break() -> None:
    async for x in items(5):
        if x == 1:
            break


async def left_by_return() -> int:
    async for x in items(5):
        if x == 2:
            return x
    return -1


async def left_by_raise() -> None:
    try:
        async for x in items(5):
            if x == 1:
                raise ValueError("from the body")
    except ValueError as e:
        print("raise", e)


async def left_by_cancel() -> None:
    try:
        async for x in items(5):
            await asyncio.sleep(10)
    except asyncio.CancelledError:
        print("cancel")
        raise


async def main() -> None:
    await left_by_break()
    print("break", await released())
    print("return", await left_by_return(), await released())
    await left_by_raise()
    print("raised", await released())
    t = asyncio.create_task(left_by_cancel())
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    t.cancel()
    try:
        await t
    except asyncio.CancelledError:
        print("task cancelled", t.cancelled(), await released())
    async for x in items(2):
        pass
    print("end", await released())
    await left_nested()
    inner = await released()
    print("nested", refs[-2]() is None, inner)


asyncio.run(main())
