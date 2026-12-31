# Asynchronous generator expressions that async for or an asynchronous comprehension iterates:
# an async first clause over an async generator's call (made where the loop iterates it, its
# arguments evaluated here) or over an object of an async iterator class (constructed here), an
# await in the element, an if clause, a later async clause, a method, a break that skips else.
# A method's receiver is read before the call's arguments, which may bind its name to another
# object, as CPython resolves the method before evaluating them.
import asyncio


async def items(n: int):
    for i in range(n):
        await asyncio.sleep(0)
        yield i


async def double(x: int) -> int:
    await asyncio.sleep(0)
    return x * 2


class Count:
    def __init__(self, n: int) -> None:
        print("constructed", n)
        self.n = n

    def __aiter__(self) -> "Count":
        return self

    async def __anext__(self) -> int:
        if self.n == 0:
            raise StopAsyncIteration
        self.n -= 1
        return self.n


class Bag:
    def __init__(self) -> None:
        self.n = 3

    async def each(self):
        for i in range(self.n):
            yield i + 100


class Tag:
    def __init__(self, n: int) -> None:
        self.n = n

    async def each(self, skip: int):
        await asyncio.sleep(0)
        yield self.n + skip


def rebind() -> int:
    global tag
    tag = Tag(200)
    return 0


tag = Tag(100)


async def main() -> None:
    async for y in (x * 10 async for x in items(3)):
        print("async first", y)
    xs = [1, 2, 3]
    async for y in (await double(x) for x in xs):
        print("await element", y)
    print([y async for y in (x + 1 async for x in items(4) if x % 2 == 0)])
    print([z async for z in (y for x in xs async for y in items(x))])
    b = Bag()
    async for v in (w - 100 async for w in b.each()):
        print("method", v)
    async for v in (x async for x in items(5)):
        if v == 2:
            break
    else:
        print("not printed")
    c = Count(2)
    print("before the loop")
    async for y in (x async for x in c):
        print("count", y)
    async for y in (x * 3 async for x in Count(1)):
        print("constructed before it runs", y)
    async for v in (w async for w in tag.each(rebind())):
        print("receiver read first", v)
    async for v in (w async for w in tag.each(skip=rebind())):
        print("receiver read first, keyword", v)
    print("done")




asyncio.run(main())
