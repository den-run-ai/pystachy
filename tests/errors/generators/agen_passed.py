# error: an async generator object is supported where async for iterates it as the call makes it
# passing an async generator's object to a function is not supported: iterate the call where it is
# made, async for x in items(3)
async def items(n: int):
    for i in range(n):
        yield i



async def consume(g) -> None:
    async for x in g:
        print(x)


async def main() -> None:
    await consume(items(3))
