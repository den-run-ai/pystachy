# asyncio's reprs leave out what CPython reads from frames and code objects: a Future's done
# callbacks (cb=[f() at FILE:LINE]) and a Task's coroutine (coro=<f() done, defined at
# FILE:LINE>); the event loop is base_events.BaseEventLoop, where CPython's is a
# _UnixSelectorEventLoop (lib/compatibility.md#asyncio)
import asyncio


def report(fut) -> None:
    pass


async def answer() -> int:
    await asyncio.sleep(0)
    return 42


async def main() -> None:
    loop = asyncio.get_running_loop()
    fut = loop.create_future()
    fut.add_done_callback(report)
    print(fut)
    t = asyncio.create_task(answer())
    await t
    print(t)
    print(loop)
    fut.set_result(None)


asyncio.run(main())
