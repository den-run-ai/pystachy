# error: an async generator object is supported where async for iterates it as the call makes it
# __anext__() of an async generator's object is not supported: async for x in items(3) takes each
# item
async def items(n: int):
    for i in range(n):
        yield i



async def main() -> None:
    print(await items(3).__anext__())
