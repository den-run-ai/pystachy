# async def and await (PEP 492): a call makes a coroutine object and runs none of its body;
# await runs a coroutine until it returns, and gives what it returns. A driver runs the outermost
# one with send(None) until its StopIteration, whose value is what that coroutine returned. Async
# methods, static and class methods, nested async defs that read the variables around them,
# recursion, coroutines kept in lists and fields, and Coroutine[Y, S, R] annotations.
from collections.abc import Coroutine


async def double(n: int) -> int:
    print("double", n)
    return n * 2


async def total(xs: list[int]) -> int:
    s = 0
    for x in xs:
        s += await double(x)
    return s


async def fib(n: int) -> int:
    if n <= 1:
        return n
    return await fib(n - 1) + await fib(n - 2)


async def greet(name):
    return "hello " + name


async def nothing() -> None:
    print("nothing runs")


def run(c):
    steps = 0
    try:
        while True:
            c.send(None)
            steps += 1
    except StopIteration as e:
        print("steps", steps)
        return e.value


c = total([1, 2, 3])
print("before send")
print(run(c))
print(run(fib(12)))
print(run(greet("world")))
print(run(nothing()))


class Counter:
    def __init__(self, start: int) -> None:
        self.n = start

    async def bump(self, by: int) -> int:
        self.n += by
        return self.n

    async def twice(self) -> int:
        await self.bump(1)
        return await self.bump(1)

    @staticmethod
    async def zero() -> int:
        return 0

    @classmethod
    async def make(cls, start: int) -> "Counter":
        return cls(start)


k = Counter(10)
print(run(k.twice()), k.n)
print(run(Counter.zero()))
made = run(Counter.make(5))
print(made.n)


def outer(base: int) -> Coroutine[None, None, int]:
    async def inner(x: int) -> int:
        return base + x

    return inner(1)


print(run(outer(40)))


async def chain(c: Coroutine[None, None, int]) -> int:
    return await c + 1


print(run(chain(double(4))))
pending: list[Coroutine[None, None, int]] = [double(5), fib(5), total([4])]
print([run(p) for p in pending])


class Job:
    def __init__(self, c: Coroutine[None, None, int]) -> None:
        self.c = c


j = Job(fib(10))
print(run(j.c))


async def maybe(flag: bool) -> str | None:
    if flag:
        return "yes"
    return None


print(run(maybe(True)), run(maybe(False)))
