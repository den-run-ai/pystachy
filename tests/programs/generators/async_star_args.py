# A coroutine function called with unpacked arguments of a length known only as the program runs,
# as a def's call is: its coroutine takes them, and a wrong number raises TypeError at the call
# (#2298).
import asyncio


async def add(a: int, b: int) -> int:
    return a + b


async def total(*xs: int) -> int:
    return sum(xs)


class Pair:
    async def mul(self, a: int, b: int) -> int:
        return a * b


async def main() -> None:
    xs = [1, 2]
    print(await add(*xs))
    print(await add(*map(int, "34")))
    print(await add(1, *[5]))
    print(await total(*[1, 2, 3]))
    print(await Pair().mul(*[3, 4]))
    one = [1]
    try:
        await add(*one)
    except TypeError as e:
        print("TypeError", e)


print(asyncio.run(add(*[1, 2])))
asyncio.run(main())
