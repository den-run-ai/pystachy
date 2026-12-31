async def add(a: int, b: int) -> int:
    return a + b

async def outer() -> int:
    x = await add(1, 2)
    y = await add(x, 10)
    return x * y

c = outer()
try:
    c.send(None)
except StopIteration as e:
    print("result", e.value)
