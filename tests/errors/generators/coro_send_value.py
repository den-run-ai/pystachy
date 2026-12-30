# error: cannot send int to a coroutine: send(None) is supported
async def answer() -> int:
    return 42


c = answer()
c.send(1)
