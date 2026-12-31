import asyncio

async def add(a: int, b: int) -> int:
    return a + b

def add_sync(a: int, b: int) -> int:
    return a + b

xs = [1, 2]
print(add_sync(*xs), add_sync(*map(int, "34")))
print(asyncio.run(add(*xs)))
