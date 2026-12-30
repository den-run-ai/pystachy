# An event loop with no callback ready and no timer scheduled raises RuntimeError, where CPython's
# waits for ever: no other thread or I/O can schedule a callback in a Pystachy program
# (lib/compatibility.md#asyncio). Here CPython's thread sets the future's result, and its run
# ends; Pystachy starts no thread.
import asyncio
import threading


async def main() -> None:
    loop = asyncio.get_running_loop()
    fut = loop.create_future()

    def later() -> None:
        loop.call_soon_threadsafe(fut.set_result, None)

    t = threading.Thread(target=later)
    try:
        t.start()
    except NotImplementedError as e:
        print("no thread:", e)
    await fut
    print("done")


try:
    asyncio.run(main())
except RuntimeError as e:
    print("RuntimeError:", e)
print("end")
