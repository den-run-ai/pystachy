# asyncio's functions that Pystachy's port leaves out raise NotImplementedError with a remedy,
# where CPython runs them: wait(), as_completed(), shield(), to_thread(), loop.run_in_executor(),
# gather(return_exceptions=True), gather() of no awaitables, and a Future that a program makes
# given a result other than None (lib/compatibility.md#asyncio)
import asyncio


async def one() -> int:
    await asyncio.sleep(0)
    return 1


def work() -> int:
    return 2


async def main() -> None:
    t = asyncio.create_task(one())
    for name in ["wait", "as_completed", "shield", "to_thread", "run_in_executor", "return_exceptions", "empty", "set_result"]:
        try:
            if name == "wait":
                await asyncio.wait([t])
            elif name == "as_completed":
                asyncio.as_completed([t])
            elif name == "shield":
                asyncio.shield(t)
            elif name == "to_thread":
                await asyncio.to_thread(work)
            elif name == "run_in_executor":
                await asyncio.get_running_loop().run_in_executor(None, work)
            elif name == "return_exceptions":
                await asyncio.gather(one(), one(), return_exceptions=True)
            elif name == "empty":
                await asyncio.gather()
            else:
                asyncio.get_running_loop().create_future().set_result(3)
        except NotImplementedError as e:
            print(name, "NotImplementedError:", e)
    print(await t)


asyncio.run(main())
