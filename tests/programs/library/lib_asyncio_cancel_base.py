# CancelledError derives from BaseException, not Exception, in CPython 3.13: except Exception
# lets a task's cancellation go on, and except BaseException catches it.
import asyncio


async def guarded() -> str:
    try:
        await asyncio.sleep(10)
    except Exception:
        return "caught by except Exception"
    return "woke"


async def broad() -> str:
    try:
        await asyncio.sleep(10)
    except BaseException as e:
        return "caught by except BaseException: " + type(e).__name__
    return "woke"


async def main() -> None:
    print(issubclass(asyncio.CancelledError, Exception), issubclass(asyncio.CancelledError, BaseException))
    t = asyncio.create_task(guarded())
    await asyncio.sleep(0)
    t.cancel()
    try:
        await t
    except asyncio.CancelledError:
        print("guarded was cancelled", t.cancelled())
    b = asyncio.create_task(broad())
    await asyncio.sleep(0)
    b.cancel()
    print(await b, b.cancelled())
    try:
        raise asyncio.CancelledError("direct")
    except Exception:
        print("except Exception caught it")
    except BaseException as e:
        print("except BaseException caught it:", e)


asyncio.run(main())
