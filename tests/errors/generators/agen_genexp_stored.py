# error: an asynchronous generator expression is supported where async for, or an asynchronous comprehension, iterates it
# an asynchronous generator expression stored before the asynchronous comprehension that iterates
# it, which CPython runs: the comprehension may iterate only one that it makes itself, as in
# [y async for y in (await double(x) for x in xs)]
import asyncio


async def double(x: int) -> int:
    await asyncio.sleep(0)
    return x * 2


async def main() -> None:
    g = (await double(x) for x in [1, 2])
    print([y async for y in g])


asyncio.run(main())
