# error: an async generator object is supported where async for iterates it as the call makes it
# iterating one async generator's object twice (CPython's second loop takes no item) needs the
# object stored, which is not supported: iterate a new call each time
async def items(n: int):
    for i in range(n):
        yield i


async def main() -> None:
    g = items(3)
    async for x in g:
        print(x)
    async for x in g:
        print(x)
