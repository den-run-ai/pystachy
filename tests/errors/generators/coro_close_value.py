# error: the value of coroutine.close() is not supported
async def answer() -> int:
    return 42


c = answer()
x = c.close()
