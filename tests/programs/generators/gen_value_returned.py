# A generator's or a coroutine's returned value, which yield from or await gives, read as the
# type it returns: an int stored into a union, and a union that a test then narrows (#2286: the
# default IR check warned that the union's box had no payload of its tag, as the word the promise
# held was read with no type).
from collections.abc import Generator


def sub_int() -> Generator[int, None, int]:
    yield 0
    return 5


def sub_union(flag: bool) -> Generator[int, None, int | str]:
    yield 1
    if flag:
        return "s"
    return 7


def delegate() -> Generator[int, None, None]:
    a = yield from sub_int()
    x: int | str = a
    print(x)
    b = yield from sub_union(True)
    print(b, isinstance(b, str))
    c = yield from sub_union(False)
    if isinstance(c, int):
        print(c + 1)
    yield 2


async def one() -> int:
    return 1


async def either(flag: bool) -> int | str:
    return "t" if flag else 3


async def main() -> None:
    x: int | str = await one()
    print(x)
    y = await either(True)
    print(y, isinstance(y, str))
    z = await either(False)
    if isinstance(z, int):
        print(z + 1)


def run(c):
    try:
        c.send(None)
    except StopIteration as e:
        return e.value


print(list(delegate()))
run(main())
