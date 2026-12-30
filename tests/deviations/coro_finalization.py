# Documented deviation: a suspended coroutine that the program drops without finishing or
# closing it is never closed, so its finally blocks do not run; CPython closes it as its last
# reference goes (here at del: "release" before "after del"). close() closes it as CPython does.
from collections.abc import Generator


class Pause:
    def __await__(self) -> Generator[None, None, None]:
        yield


async def held(name: str) -> None:
    print("acquire", name)
    try:
        await Pause()
    finally:
        print("release", name)


c = held("a")
c.send(None)
del c
print("after del")
d = held("b")
d.send(None)
d.close()
print("end")
