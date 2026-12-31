# error: an async generator object is supported where async for iterates it as the call makes it
# returning an async generator's object from a function is not supported: iterate the call where
# it is made, async for x in items(3)
async def items(n: int):
    for i in range(n):
        yield i


def make():
    return items(3)


async def main() -> None:
    async for x in make():
        print(x)
