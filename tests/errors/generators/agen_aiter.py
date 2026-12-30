# error: an async generator object is supported where async for iterates it as the call makes it
# aiter() of an async generator's object is not supported: async for x in items(3) iterates it
async def items(n: int):
    for i in range(n):
        yield i



async def main() -> None:
    async for x in aiter(items(3)):
        print(x)
