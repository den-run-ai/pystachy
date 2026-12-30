# wait_for() and timeout(): a result in time, TimeoutError where the timeout ends first (the
# awaited coroutine is cancelled), a timeout of 0 or None, and asyncio.TimeoutError, which is
# the builtin TimeoutError (in two coroutines, each small enough for the Lean checks).
import asyncio


async def slow(n: int) -> int:
    try:
        await asyncio.sleep(5)
    except asyncio.CancelledError:
        print("slow", n, "cancelled")
        raise
    return n


async def quick(n: int) -> int:
    await asyncio.sleep(0)
    return n + 1


async def waits() -> None:
    print(await asyncio.wait_for(quick(1), 5))
    print(await asyncio.wait_for(quick(2), None))
    try:
        await asyncio.wait_for(slow(3), 0.01)
    except TimeoutError:
        print("wait_for timed out")
    try:
        await asyncio.wait_for(slow(4), 0)
    except TimeoutError:
        print("timeout 0")
    t = asyncio.create_task(quick(5))
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    print(await asyncio.wait_for(t, 0))


async def blocks() -> None:
    try:
        async with asyncio.timeout(0.01):
            await slow(6)
    except TimeoutError:
        print("timeout() expired")
    async with asyncio.timeout(5) as cm:
        print(await quick(7), cm.expired())
    print(cm.expired())
    async with asyncio.timeout(None):
        print(await quick(8))
    print(asyncio.TimeoutError is TimeoutError)


async def main() -> None:
    await waits()
    await blocks()


asyncio.run(main())
