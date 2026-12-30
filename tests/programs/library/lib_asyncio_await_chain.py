# An exception that a coroutine raises after an await crosses two more awaits to the caller,
# running the finally block on its way, as a value returned the same way does.
import asyncio


class AppError(Exception):
    pass


async def level3(n: int) -> int:
    await asyncio.sleep(0)
    if n > 2:
        raise AppError(f"too big: {n}")
    return n


async def level2(n: int) -> int:
    return await level3(n) + 1


async def level1(n: int) -> int:
    try:
        return await level2(n) * 2
    finally:
        print("level1 cleanup", n)


async def main() -> None:
    print(await level1(1))
    try:
        await level1(5)
    except AppError as e:
        print("caught", e)


asyncio.run(main())
