# The event loop's own API: new_event_loop(), run_until_complete() of a coroutine, a task and
# gather()'s future, call_soon(), call_later() and call_at() with arguments, a handle's cancel(),
# time(), stop() and run_forever(), get_running_loop() and current_task().
import asyncio


async def add(a: int, b: int) -> int:
    await asyncio.sleep(0)
    return a + b


def note(what: str, n: int) -> None:
    print("note", what, n)


async def main() -> None:
    loop = asyncio.get_running_loop()
    print(loop.is_running(), loop.is_closed(), loop is asyncio.get_event_loop())
    task = asyncio.current_task()
    print(task is not None and task.get_name() == "Task-1")
    loop.call_soon(note, "soon", 1)
    h = loop.call_soon(note, "never", 0)
    h.cancel()
    print(h.cancelled())
    t0 = loop.time()
    later = loop.call_later(0.01, note, "later", 2)
    at = loop.call_at(t0 + 0.04, note, "at", 3)
    print(later.when() >= t0 + 0.01, at.when() == t0 + 0.04)
    await asyncio.sleep(0.06)
    print(loop.time() - t0 >= 0.04)


asyncio.run(main())
loop = asyncio.new_event_loop()
asyncio.set_event_loop(loop)
print(loop.is_running(), loop.is_closed())
print(loop.run_until_complete(add(1, 2)))
t = loop.create_task(add(3, 4), name="adder")
print(t.get_name(), loop.run_until_complete(t))
print(loop.run_until_complete(asyncio.gather(add(5, 6), add(7, 8))))
loop.call_soon(note, "before stop", 4)
loop.call_soon(loop.stop)
loop.run_forever()
loop.close()
print(loop.is_closed())
c = add(0, 0)
try:
    loop.run_until_complete(c)
except RuntimeError as e:
    print(e)
c.close()
try:
    asyncio.get_running_loop()
except RuntimeError as e:
    print(e)
