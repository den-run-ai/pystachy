import asyncio
import functools

def logged(fn):
    @functools.wraps(fn)
    async def wrapper(*args):
        print("call", fn.__name__, args)
        r = await fn(*args)
        print("ret", r)
        return r
    return wrapper

@logged
async def add(a: int, b: int) -> int:
    await asyncio.sleep(0)
    return a + b

print(asyncio.run(add(2, 3)))
