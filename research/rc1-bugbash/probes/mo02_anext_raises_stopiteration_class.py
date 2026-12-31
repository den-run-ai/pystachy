import asyncio

class It:
    def __aiter__(self) -> "It":
        return self
    async def __anext__(self) -> int:
        raise StopIteration

async def main() -> None:
    try:
        async for v in It():
            print(v)
    except StopIteration:
        print("StopIteration escaped")
    except RuntimeError as e:
        print("RuntimeError", e)

asyncio.run(main())
