# An async generator function that nothing calls: its declaration compiles, as CPython's.
async def ticks():
    yield 1
