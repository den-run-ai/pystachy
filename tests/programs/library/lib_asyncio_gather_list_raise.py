# asyncio.gather(*aws) of a list: the first exception that a child raises is what the await
# raises, while the other children run on; cancelling the task that awaits the gathering cancels
# each child that has not finished, and then that task.
import asyncio


async def work(i: int, fail: bool) -> int:
    await asyncio.sleep(0)
    if fail:
        raise ValueError(f"child {i}")
    await asyncio.sleep(0)
    print("finished", i)
    return i


async def slow(i: int) -> int:
    try:
        await asyncio.sleep(10)
    except asyncio.CancelledError:
        print("cancelled", i)
        raise
    return i


async def runner() -> None:
    aws = [slow(i) for i in range(3)]
    print(await asyncio.gather(*aws))


async def main() -> None:
    aws = [work(i, i == 1) for i in range(3)]
    try:
        print(await asyncio.gather(*aws))
    except ValueError as e:
        print("raised", e)
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    t = asyncio.create_task(runner())
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    t.cancel()
    try:
        await t
    except asyncio.CancelledError:
        print("outer cancelled", t.cancelled())


asyncio.run(main())
