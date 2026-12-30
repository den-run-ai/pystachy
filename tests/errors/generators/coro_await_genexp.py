# error: an await in a generator expression (an asynchronous generator expression) is not supported yet
async def double(x: int) -> int:
    return x * 2


async def run() -> int:
    g = (await double(x) for x in range(3))
    return 0


run().send(None)
