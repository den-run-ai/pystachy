class Waiter:
    def __await__(self):
        yield
        return 5

async def f() -> int:
    try:
        return await Waiter()
    except KeyError:
        return -1

c = f()
c.send(None)
try:
    c.throw(KeyError("k"))
except StopIteration as e:
    print(e.value)
