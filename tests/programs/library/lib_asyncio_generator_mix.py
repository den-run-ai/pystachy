# A generator interleaved with a coroutine: a for loop over the generator awaits in its body,
# and a comprehension that awaits iterates a generator that next() has started.
import asyncio


def numbers(n: int):
    for i in range(n):
        yield i * i


async def process(x: int) -> int:
    await asyncio.sleep(0)
    return x + 1


async def main() -> None:
    out = []
    for x in numbers(5):
        out.append(await process(x))
    print(out)
    gen = numbers(3)
    first = next(gen)
    rest = [await process(v) for v in gen]
    print(first, rest)


asyncio.run(main())
