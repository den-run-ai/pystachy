# The worked example in docs/concurrency.md: asyncio.run() with create_task(), a bounded Queue
# between a producer and a consumer, gather() and a timeout. Keep the two copies identical.
import asyncio


async def produce(queue: asyncio.Queue[int], count: int) -> None:
    for item in range(count):
        await queue.put(item)  # waits while the queue holds two items
        print("put", item)
    await queue.put(-1)  # tells the consumer to stop


async def consume(queue: asyncio.Queue[int]) -> int:
    total = 0
    while True:
        item = await queue.get()
        if item < 0:
            return total
        print("got", item)
        total += item


async def square(n: int) -> int:
    await asyncio.sleep(0)  # lets the other tasks run
    return n * n


async def main() -> None:
    queue: asyncio.Queue[int] = asyncio.Queue(maxsize=2)
    producer = asyncio.create_task(produce(queue, 4))
    total = await consume(queue)  # put 0, put 1, got 0, got 1, put 2, put 3, got 2, got 3
    await producer
    print("total", total)  # total 6
    squares = await asyncio.gather(square(1), square(2), square(3))
    print("squares", squares)  # squares [1, 4, 9]
    try:
        async with asyncio.timeout(0.01):
            await asyncio.sleep(10)
    except TimeoutError:
        print("timed out")  # timed out


asyncio.run(main())
