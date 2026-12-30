# A Future that a program makes holds None: set_result(None), set_exception(), cancel(), its
# done callbacks (which the loop calls soon after, with the future, also where the callback's
# parameter is annotated), result() and exception() in each state, and await of it in a
# coroutine; a task is a Future too.
import asyncio


def report(fut) -> None:
    print("callback", fut.done(), fut.cancelled())


def annotated(fut: asyncio.Future) -> None:
    print("annotated callback", fut.done())


async def answer() -> int:
    return 42


async def main() -> None:
    loop = asyncio.get_running_loop()
    fut = loop.create_future()
    fut.add_done_callback(report)
    fut.add_done_callback(annotated)
    print(fut.done(), fut.cancelled())
    loop.call_soon(fut.set_result, None)
    print(await fut, fut.done(), fut.result())
    print(fut.exception())
    bad = loop.create_future()
    bad.set_exception(KeyError("k"))
    try:
        await bad
    except KeyError as e:
        print("future raised", repr(e), repr(bad.exception()))
    gone = asyncio.Future()
    print(gone.cancel(), gone.cancel(), gone.cancelled(), gone.done())
    try:
        gone.result()
    except asyncio.CancelledError:
        print("result() of a cancelled future")
    pending = loop.create_future()
    try:
        pending.result()
    except asyncio.InvalidStateError as e:
        print("InvalidStateError", e)
    try:
        pending.exception()
    except asyncio.InvalidStateError as e:
        print("InvalidStateError", e)
    pending.set_result(None)
    try:
        pending.set_result(None)
    except asyncio.InvalidStateError as e:
        print("InvalidStateError", e)
    print(pending.remove_done_callback(report), fut.remove_done_callback(report))
    print(asyncio.isfuture(fut), asyncio.isfuture(1))
    t = asyncio.create_task(answer())
    t.add_done_callback(annotated)
    print(await t, isinstance(t, asyncio.Future), isinstance(t, asyncio.Task), isinstance(fut, asyncio.Task))
    await asyncio.sleep(0)


asyncio.run(main())
