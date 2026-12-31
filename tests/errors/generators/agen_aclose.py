# error: an async generator object is supported where async for iterates it as the call makes it
# aclose() of an async generator's object is not supported: the async for that iterates it drops
# it where it is left
async def items(n: int):
    for i in range(n):
        yield i



async def main() -> None:
    await items(3).aclose()
