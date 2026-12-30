# error: cannot iterate over tuple[Coroutine[None,None,int],Coroutine[None,None,str]]: its items have different types
# asyncio.gather() takes awaitables of one type in Pystachy, whose results make its list, where
# CPython's list holds results of any types: await the coroutines one by one, or make them
# return one type
import asyncio


async def number() -> int:
    return 1


async def word() -> str:
    return "w"


async def main() -> None:
    print(await asyncio.gather(number(), word()))


asyncio.run(main())
