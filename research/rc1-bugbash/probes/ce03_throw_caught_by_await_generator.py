class Catcher:
    def __await__(self):
        try:
            yield
        except ValueError:
            return "inner caught"
        return "normal"

async def f() -> str:
    r = await Catcher()
    return "coroutine got " + r

c = f()
c.send(None)
try:
    c.throw(ValueError("x"))
except StopIteration as e:
    print(e.value)
