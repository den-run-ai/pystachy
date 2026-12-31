async def f() -> int:
    print("never")
    return 1

c = f()
c.close()
try:
    c.send(None)
except RuntimeError as e:
    print("RuntimeError", e)
