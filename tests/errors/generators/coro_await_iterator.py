# error: await of a Lazy object is supported where its __await__ is a generator method (one that yields)
from collections.abc import Iterator


class Lazy:
    def __await__(self) -> Iterator[int]:
        return iter([1, 2])


async def run() -> None:
    await Lazy()


run().send(None)
