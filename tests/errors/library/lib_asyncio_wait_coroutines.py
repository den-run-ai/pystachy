# error: set elements must be int or str, objects, or tuples of int, bool, str, str | None and objects, not Coroutine[None,None,int] (compiling asyncio.tasks.wait(
# asyncio.wait() takes futures: coroutines, which CPython refuses with TypeError when the call
# runs, are an error at compile time, as a set of them; make tasks of them, as in
# asyncio.wait([asyncio.create_task(c) for c in coros])
import asyncio


async def one(n: int) -> int:
    return n


async def main() -> None:
    done, pending = await asyncio.wait([one(1), one(2)])
    print(len(done), len(pending))


asyncio.run(main())
