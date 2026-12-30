# asyncio.shield() of a finished task gives an object of its own, which gives the task's result,
# where CPython gives the task itself: shield() gives one type (lib/compatibility.md#asyncio)
import asyncio


async def one() -> int:
    return 1


async def main() -> None:
    t = asyncio.create_task(one())
    await t
    s = asyncio.shield(t)
    print(s is t, await s)


asyncio.run(main())
