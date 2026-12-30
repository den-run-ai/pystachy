# async with (PEP 492): the manager's __aenter__() is awaited and its value bound, then the
# block runs; __aexit__ is awaited as it is left: with None, None, None at its end and at break,
# continue and return, or with the exception that leaves it, which a true result suppresses.
# Several managers nest; the awaits of __aenter__ and __aexit__ suspend the coroutine. A manager
# whose __aenter__ or __aexit__ gives no awaitable raises CPython's TypeError.
from collections.abc import Generator
from types import TracebackType


class Pause:
    def __await__(self) -> Generator[None, None, None]:
        yield


class CM:
    def __init__(self, name: str, suppress: bool = False) -> None:
        self.name = name
        self.suppress = suppress

    async def __aenter__(self) -> str:
        print("enter", self.name)
        await Pause()
        return self.name.upper()

    async def __aexit__(self, t: type[BaseException] | None, v: BaseException | None, tb: TracebackType | None) -> bool:
        print("exit", self.name, t is not None, repr(v))
        await Pause()
        return self.suppress


def run(c) -> None:
    steps = 0
    try:
        while True:
            c.send(None)
            steps += 1
    except StopIteration as e:
        print("returned", e.value, "after", steps, "steps")


async def several() -> str:
    async with CM("a") as x, CM("b") as y:
        print("body", x, y)
    async with CM("s", True):
        raise ValueError("suppressed")
    print("after suppressed")
    return x + y


async def leaving() -> str:
    for i in range(3):
        async with CM("loop" + str(i)):
            if i == 0:
                continue
            if i == 1:
                break
    try:
        async with CM("kept"):
            raise KeyError("goes on")
    except KeyError as e:
        print("caught", repr(e))
    async with CM("r") as r:
        return r


run(several())
run(leaving())


async def nested() -> int:
    total = 0
    async with CM("outer"):
        async with CM("inner") as name:
            total += len(name)
            await Pause()
    return total


run(nested())


class BadEnter:
    def __aenter__(self) -> int:
        return 5

    async def __aexit__(self, t: type[BaseException] | None, v: BaseException | None, tb: TracebackType | None) -> bool:
        return False


class BadExit:
    async def __aenter__(self) -> int:
        return 5

    def __aexit__(self, t: type[BaseException] | None, v: BaseException | None, tb: TracebackType | None) -> int:
        return 7


async def bad_enter() -> None:
    async with BadEnter():
        print("not reached")


async def bad_exit() -> None:
    async with BadExit() as five:
        print("body", five)


for c in [bad_enter(), bad_exit()]:
    try:
        c.send(None)
    except TypeError as e:
        print("TypeError", e)
