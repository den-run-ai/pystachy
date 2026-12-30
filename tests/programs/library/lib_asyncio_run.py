# asyncio.run() of a coroutine that sleeps, makes tasks and gathers coroutines and tasks: the
# tasks interleave where each sleeps (sleep(0) yields once, so the order is the loop's), and run()
# returns the main coroutine's result.
import asyncio


async def count(name: str, n: int) -> int:
    total = 0
    for i in range(n):
        print(name, i)
        total += i
        await asyncio.sleep(0)
    return total


async def square(n: int) -> int:
    await asyncio.sleep(0)
    return n * n


async def main() -> int:
    a = asyncio.create_task(count("a", 3))
    b = asyncio.create_task(count("b", 2))
    print("created", a.done(), b.done())
    x = await a
    y = await b
    print("results", x, y, a.done(), b.result())
    squares = await asyncio.gather(square(1), square(2), square(3))
    print(squares, sum(squares))
    tasks = await asyncio.gather(a, b)
    print("again", tasks)
    words = await asyncio.gather(asyncio.sleep(0, "x"), asyncio.sleep(0.001, "y"))
    print(words)
    return x + y


print(asyncio.run(main()))
print(asyncio.run(count("c", 1)))
