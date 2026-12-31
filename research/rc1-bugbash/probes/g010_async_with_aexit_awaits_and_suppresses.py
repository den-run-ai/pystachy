import asyncio

class Retry:
    def __init__(self) -> None:
        self.n = 0
    async def __aenter__(self) -> "Retry":
        self.n += 1
        return self
    async def __aexit__(self, et, ev, tb) -> bool:
        await asyncio.sleep(0)
        return et is not None and self.n < 3

async def main() -> None:
    r = Retry()
    attempts = []
    for _ in range(4):
        async with r:
            attempts.append(r.n)
            raise ConnectionError("x")
    print(attempts)

try:
    asyncio.run(main())
except ConnectionError:
    print("escaped on third")
