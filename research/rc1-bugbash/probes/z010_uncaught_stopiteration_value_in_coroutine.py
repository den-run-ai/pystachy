class W:
    def __await__(self):
        yield
        return 1

async def f() -> int:
    return await W()

c = f()
c.send(None)
c.send(None)
