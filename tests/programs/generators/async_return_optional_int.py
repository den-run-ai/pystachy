# An unannotated coroutine that returns a number and also None: its result is a number or None,
# as a def's is, whether the None comes first or last, from return None or a bare return (#2298).
import asyncio


async def maybe(n: int):
    if n > 0:
        return n
    return None


async def first_none(n: int):
    if n < 0:
        return None
    return n * 2


async def bare(x: float):
    if x:
        return x
    return


async def flag(b: bool):
    if b:
        return True
    return None


async def main() -> None:
    print(await maybe(2), await maybe(0))
    print(await first_none(3), await first_none(-1))
    print(await bare(1.5), await bare(0.0))
    print(await flag(True), await flag(False))
    r = await maybe(5)
    if r is not None:
        print(r + 1)


print(asyncio.run(maybe(2)))
asyncio.run(main())
