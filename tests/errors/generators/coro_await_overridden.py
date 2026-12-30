# error: await of a Base object is not supported where a class derived from it, Ready, defines its own __await__
from collections.abc import Generator


class Base:
    pass


class Ready(Base):
    def __await__(self) -> Generator[None, None, int]:
        yield
        return 1


async def run(x: Base) -> None:
    await x


run(Ready()).send(None)
