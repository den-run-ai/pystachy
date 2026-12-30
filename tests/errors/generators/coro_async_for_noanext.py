# error: 'async for' received an object from __aiter__ that does not implement __anext__: int
class Odd:
    def __aiter__(self) -> int:
        return 5


async def run() -> None:
    async for x in Odd():
        print(x)


run().send(None)
