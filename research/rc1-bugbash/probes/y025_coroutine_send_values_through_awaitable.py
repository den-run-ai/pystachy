class Recv:
    def __await__(self):
        v = yield
        return v

async def f() -> int:
    a = await Recv()
    b = await Recv()
    return a + b

c = f()
c.send(None)
c.send(3)
try:
    c.send(4)
except StopIteration as e:
    print(e.value)
