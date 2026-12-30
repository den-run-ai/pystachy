# error: await of a Ticker object, whose __await__ yields int, is not supported
from collections.abc import Generator


class Ticker:
    def __await__(self) -> Generator[int, None, None]:
        yield 1


async def run() -> None:
    await Ticker()


run().send(None)
