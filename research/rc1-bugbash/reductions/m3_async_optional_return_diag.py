async def maybe(n: int):
    if n > 0:
        return n
    return None

c = maybe(2)
try:
    c.send(None)
except StopIteration as e:
    print(e.value)
