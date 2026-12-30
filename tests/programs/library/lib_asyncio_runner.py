# asyncio.Runner runs one coroutine after another on the loop it keeps until the with block ends.
import asyncio


async def step(n: int) -> int:
    await asyncio.sleep(0)
    return n


with asyncio.Runner() as runner:
    print(runner.run(step(1)))
    print(runner.run(step(2)))
