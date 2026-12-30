# error: await of a Future object is not supported where a class derived from it, _PystachyFuture, defines its own __await__
# A Future that a program makes with asyncio.Future() may be awaited in CPython; in Pystachy's
# port, Task and the future that loop.create_future() makes give await their own results, so
# await of an object whose class is Future does not compile: make the future with
# loop.create_future(), which can be awaited
import asyncio


async def main() -> None:
    fut = asyncio.Future()
    asyncio.get_running_loop().call_soon(fut.set_result, None)
    await fut


asyncio.run(main())
