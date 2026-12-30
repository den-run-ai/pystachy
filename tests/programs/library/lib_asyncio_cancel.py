# Task.cancel(): the task's coroutine gets CancelledError where it waits, may catch it, and the
# task is cancelled once it lets it go; cancel(msg) passes the message on; a task that is done
# cannot be cancelled; cancelling() and uncancel() count the requests.
import asyncio


async def sleeper() -> str:
    await asyncio.sleep(10)
    return "woke"


async def stubborn() -> str:
    try:
        await asyncio.sleep(10)
    except asyncio.CancelledError:
        print("stubborn caught CancelledError")
        return "refused"
    return "woke"


async def cleanup() -> str:
    try:
        await asyncio.sleep(10)
    finally:
        print("cleanup ran")
    return "woke"


async def main() -> None:
    t = asyncio.create_task(sleeper())
    await asyncio.sleep(0)
    print(t.cancel(), t.cancelling(), t.cancelled(), t.done())
    try:
        await t
    except asyncio.CancelledError:
        print("await raised CancelledError", t.cancelled(), t.done())
    s = asyncio.create_task(stubborn())
    await asyncio.sleep(0)
    s.cancel()
    print(await s, s.cancelled())
    c = asyncio.create_task(cleanup())
    await asyncio.sleep(0)
    c.cancel("go away")
    try:
        await c
    except asyncio.CancelledError as e:
        print("message", e)
    print(c.cancel(), t.cancel())
    early = asyncio.create_task(sleeper())
    early.cancel()
    try:
        await early
    except asyncio.CancelledError:
        print("cancelled before it ran", early.cancelled())
    u = asyncio.create_task(sleeper())
    await asyncio.sleep(0)
    u.cancel()
    u.cancel()
    print(u.cancelling(), u.uncancel(), u.uncancel(), u.uncancel())
    try:
        await u
    except asyncio.CancelledError:
        print("u cancelled anyway", u.cancelled())
    try:
        t.result()
    except asyncio.CancelledError:
        print("result() of a cancelled task raises CancelledError")


asyncio.run(main())
