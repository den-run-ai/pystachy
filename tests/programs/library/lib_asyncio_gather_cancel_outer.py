# Cancelling a task that awaits gather() of two coroutines cancels both children, each of which
# sees CancelledError, and then the task.
import asyncio


async def child(i: int, log: list[str]) -> None:
    try:
        await asyncio.sleep(10)
    except asyncio.CancelledError:
        log.append(f"child {i} cancelled")
        raise


async def parent(log: list[str]) -> None:
    await asyncio.gather(child(1, log), child(2, log))


async def main() -> None:
    log: list[str] = []
    t = asyncio.create_task(parent(log))
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    t.cancel()
    try:
        await t
    except asyncio.CancelledError:
        log.append("parent cancelled")
    print(log)


asyncio.run(main())
