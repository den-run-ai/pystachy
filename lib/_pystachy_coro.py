"""Pystachy's own: the step of a coroutine, which asyncio's Task takes (lib/asyncio/tasks.py).

CPython's Task sends None to its coroutine, or throws an exception into it, and catches the
StopIteration that ends it, whose value is what the coroutine returned. That value has no static
type where a Task holds its coroutine in a field, so these functions run a step and tell whether
the coroutine finished, keeping its value until result() takes it (docs/internals.md#coroutines):

- step(coro) sends None to coro; throw(coro, exc) throws exc into it. Each returns True where
  coro finished then, False where it suspended; what coro raises goes on, as from send() and
  throw(), and a coroutine that has finished raises RuntimeError.
- result(coro) returns what finished coro returned, once; a coroutine that has not finished, or
  whose result was taken already, raises RuntimeError.
- peek(coro) returns what finished coro returned, and keeps it; a coroutine that has not finished,
  or whose result was taken, raises RuntimeError.

And two tests that the static type of a value decides, so that asyncio compiles only what a
coroutine needs, or only what a future needs:

- iscoroutine(obj) tells whether obj is a coroutine.
- ensure(obj, loop) wraps coroutine obj in a task of loop (loop.create_task(obj), closing obj
  where that raises RuntimeError) and returns any other obj as it is (asyncio's ensure_future()).
"""


def step(coro) -> bool:
    return __pys_coro_step(coro)


def throw(coro, exc) -> bool:
    return __pys_coro_throw(coro, exc)


def result(coro):
    return __pys_coro_result(coro)


def peek(coro):
    return __pys_coro_peek(coro)


def iscoroutine(obj) -> bool:
    return __pys_coro_is(obj)


def ensure(obj, loop):
    if __pys_coro_is(obj):
        try:
            return loop.create_task(obj)
        except RuntimeError:
            obj.close()
            raise
    return obj
