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

async def main() -> list[int]:
    out = []
    async for v in Countdown(4):
        out.append(v)
    return out

import asyncio
print(asyncio.run(main()))
