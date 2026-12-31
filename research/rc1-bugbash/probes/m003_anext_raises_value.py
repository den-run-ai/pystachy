import asyncio

class It:
    def __init__(self) -> None:
        self.i = 0
    def __aiter__(self) -> "It":
        return self
    async def __anext__(self) -> int:
        self.i += 1
        if self.i == 3:
            raise ValueError("boom at 3")
        return self.i

async def main() -> None:
    got = []
    try:
        async for v in It():
            got.append(v)
    except ValueError as e:
        print(got, e)

asyncio.run(main())
