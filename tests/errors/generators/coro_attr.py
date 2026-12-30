# error: 'coroutine' object attribute 'cr_frame' is not supported
async def answer() -> int:
    return 42


c = answer()
print(c.cr_frame)
