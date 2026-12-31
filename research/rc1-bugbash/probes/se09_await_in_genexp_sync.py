import asyncio

def f():
    return list(await asyncio.sleep(0, x) for x in range(2))

print("start")
