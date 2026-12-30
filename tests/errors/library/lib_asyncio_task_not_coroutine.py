# error: a coroutine was expected, got int
# A task runs a coroutine: anything else is an error at compile time, where CPython's
# create_task() raises TypeError when it is called
import asyncio


async def main() -> None:
    asyncio.create_task(5)


asyncio.run(main())
