import asyncio

class Countdown:
    def __init__(self, n: int) -> None:
        self.n = n
    def __aiter__(self):
        return self
    async def __anext__(self) -> int:
        if self.n <= 0:
            raise StopAsyncIteration
        self.n -= 1
        return self.n

async def main() -> None:
    async for v in Countdown(3):
        print(v)

asyncio.run(main())
