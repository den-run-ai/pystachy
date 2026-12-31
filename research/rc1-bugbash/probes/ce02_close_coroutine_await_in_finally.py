class W:
    def __await__(self):
        yield

async def f() -> None:
    try:
        await W()
    finally:
        await W()

c = f()
c.send(None)
try:
    c.close()
    print("closed")
except RuntimeError as e:
    print("RuntimeError", e)
