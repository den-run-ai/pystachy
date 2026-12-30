# Exceptions in asyncio: a coroutine's exception goes to the code that awaits it, a task keeps
# its exception for every await and exception(), gather() raises the first exception of its
# awaitables, and run() raises what the main coroutine raises.
import asyncio


class AppError(Exception):
    pass


async def fail(msg: str) -> int:
    await asyncio.sleep(0)
    raise ValueError(msg)


async def app_fail() -> int:
    await asyncio.sleep(0)
    raise AppError("app")


async def ok(n: int) -> int:
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    return n


async def main() -> int:
    try:
        await fail("direct")
    except ValueError as e:
        print("caught", e)
    t = asyncio.create_task(fail("task"))
    for _ in range(2):
        try:
            await t
        except ValueError as e:
            print("task raised", e)
    exc = t.exception()
    print(t.done(), t.cancelled(), type(exc).__name__, exc)
    try:
        await asyncio.gather(ok(1), fail("gathered"), ok(3))
    except ValueError as e:
        print("gather raised", e)
    a = asyncio.create_task(app_fail())
    try:
        await a
    except AppError as e:
        print("app error", e, isinstance(a.exception(), AppError))
    try:
        t.set_result(1)
    except RuntimeError as e:
        print(e)
    return await ok(9)


print(asyncio.run(main()))
try:
    asyncio.run(fail("from run"))
except ValueError as e:
    print("run raised", e)
