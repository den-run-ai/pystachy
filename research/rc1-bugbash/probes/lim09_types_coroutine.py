import types

@types.coroutine
def legacy():
    yield

async def main() -> int:
    await legacy()
    return 1

c = main()
c.send(None)
try:
    c.send(None)
except StopIteration as e:
    print(e.value)
