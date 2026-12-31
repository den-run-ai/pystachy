# A task whose exception no code retrieves is not reported: CPython's event loop writes "Task
# exception was never retrieved", with the task and the traceback, to stderr as the task is freed
# (here as the program ends); Pystachy frees no task at a time CPython does, and writes nothing
# (lib/compatibility.md#asyncio)
import asyncio


async def fail() -> int:
    await asyncio.sleep(0)
    raise ValueError("lost")


async def main() -> None:
    asyncio.create_task(fail())
    await asyncio.sleep(0.01)
    print("main done")


asyncio.run(main())
print("end")
