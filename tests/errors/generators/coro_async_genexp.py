# error: an asynchronous generator expression is supported where async for, or an asynchronous comprehension, iterates it
class Count:
    def __init__(self, n: int) -> None:
        self.n = n

    def __aiter__(self) -> "Count":
        return self

    async def __anext__(self) -> int:
        if self.n == 0:
            raise StopAsyncIteration
        self.n -= 1
        return self.n


async def run() -> None:
    g = (x async for x in Count(2))
    print(g)


run().send(None)
