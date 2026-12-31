# Values and errors flowing between coroutines: an exception that a coroutine raises after an
# await crosses two more awaits to the caller, running the finally block on its way, as a value
# returned the same way does; a for loop over a generator awaits in its body, and a comprehension
# that awaits iterates a generator that next() has started; tasks that each read their own
# Queue[str], which a dict comprehension makes, get every message until one ends them, and
# gather(*tasks) waits for all; and asyncio.Runner runs one coroutine after another on the loop it
# keeps until the with block ends.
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


async def await_chain() -> None:
    print(await level1(1))
    try:
        await level1(5)
    except AppError as e:
        print("caught", e)


def numbers(n: int):
    for i in range(n):
        yield i * i


async def process(x: int) -> int:
    await asyncio.sleep(0)
    return x + 1


async def generator_mix() -> None:
    out = []
    for x in numbers(5):
        out.append(await process(x))
    print(out)
    gen = numbers(3)
    first = next(gen)
    rest = [await process(v) for v in gen]
    print(first, rest)


async def subscriber(name: str, q: asyncio.Queue[str], log: list[str]) -> None:
    while True:
        msg = await q.get()
        if msg == "bye":
            return
        log.append(f"{name} <- {msg}")


async def broadcast() -> None:
    queues = {n: asyncio.Queue[str]() for n in ["ann", "bob"]}
    log: list[str] = []
    subs = [asyncio.create_task(subscriber(n, q, log)) for n, q in queues.items()]
    for msg in ["hi", "news", "bye"]:
        for q in queues.values():
            await q.put(msg)
    await asyncio.gather(*subs)
    print(sorted(log))


async def main() -> None:
    await await_chain()
    await generator_mix()
    await broadcast()


async def step(n: int) -> int:
    await asyncio.sleep(0)
    return n


asyncio.run(main())
with asyncio.Runner() as runner:
    print(runner.run(step(1)))
    print(runner.run(step(2)))
