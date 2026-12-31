import asyncio

def f():
    print("x")
    return await asyncio.sleep(0)

print("start")
