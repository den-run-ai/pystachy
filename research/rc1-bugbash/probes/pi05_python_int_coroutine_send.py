# pystachy: python-int
async def f(n: int) -> int:
    return n * n

c = f(2**40)
try:
    c.send(None)
except StopIteration as e:
    print(e.value)
