# error: an async generator object is supported where async for iterates it as the call makes it
# athrow() of an async generator's object is not supported
async def items(n: int):
    for i in range(n):
        yield i



async def main() -> None:
    await items(3).athrow(ValueError("x"))
