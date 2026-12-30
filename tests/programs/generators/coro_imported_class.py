# The async methods of a class of an imported module: its __aenter__ and __aexit__, which async
# with awaits, and a coroutine method (a class of an imported module whose methods were async
# defs was rejected, as if they had decorators).
from coro_resource import Resource


async def use(r: Resource) -> int:
    async with r as same:
        total = await same.fetch(2) + await r.fetch(3)
    return total


c = use(Resource("db"))
try:
    c.send(None)
except StopIteration as e:
    print("returned", e.value)
r = Resource("cache")
d = r.fetch(5)
try:
    d.send(None)
except StopIteration as e:
    print(e.value, r.log)
