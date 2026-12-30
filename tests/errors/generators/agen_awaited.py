# error: an async generator object is supported where async for iterates it as the call makes it
# an async generator's object is no awaitable (CPython's TypeError): iterate it, async for x in
# items(3)
async def items(n: int):
    for i in range(n):
        yield i



async def main() -> None:
    await items(3)
