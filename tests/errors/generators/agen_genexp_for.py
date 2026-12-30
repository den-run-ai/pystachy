# error: an asynchronous generator expression is supported where async for, or an asynchronous comprehension, iterates it
# a for loop over an asynchronous generator expression, which CPython refuses with TypeError (an
# async generator is no iterable): iterate it with async for
async def items(n: int):
    for i in range(n):
        yield i


async def main() -> None:
    for x in (y async for y in items(3)):
        print(x)
