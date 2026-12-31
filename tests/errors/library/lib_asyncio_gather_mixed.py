# error: asyncio.gather() of awaitables of different result types (int, str) is not supported
# asyncio.gather() takes awaitables of one result type in Pystachy, whose results make its list,
# where CPython's list holds results of any types: await the coroutines one by one, or make them
# return one type
import asyncio


async def number() -> int:
    return 1


async def word() -> str:
    return "w"


async def main() -> None:
    print(await asyncio.gather(number(), word()))


asyncio.run(main())
