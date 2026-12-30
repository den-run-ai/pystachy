# error: an async generator object is supported where async for iterates it as the call makes it
# storing the object an async generator function's call makes, to iterate it later (async for x in
# g), is not supported: iterate the call, async for x in items(3)
async def items(n: int):
    for i in range(n):
        yield i



async def main() -> None:
    g = items(3)
    async for x in g:
        print(x)
