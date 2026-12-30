# A coroutine's locals keep their values across awaits, whatever their names: names that a
# lowering might have chosen for its temporaries (__pys_aw0_hit, which collided with the
# temporaries of a closed earlier attempt, and __yf and __item, which the generator lowering
# uses) are the program's own, around awaits in try, except and finally blocks.
from collections.abc import Generator


class Pause:
    def __await__(self) -> Generator[None, None, int]:
        yield
        return 1


async def named() -> str:
    __pys_aw0_hit = True
    __pys_aw0_mgr = "manager"
    __yf = 10
    __item = [1, 2]
    try:
        print("inside", __pys_aw0_hit, __pys_aw0_mgr)
        __pys_aw0_hit = False
        __yf += await Pause()
        raise ValueError("x")
    except ValueError:
        __item.append(await Pause())
        __pys_aw0_mgr = "handled"
    finally:
        __yf += await Pause()
    print("after", __pys_aw0_hit, __pys_aw0_mgr, __yf, __item)
    return __pys_aw0_mgr


c = named()
n = 0
try:
    while True:
        c.send(None)
        n += 1
except StopIteration as e:
    print("steps", n, "value", e.value)
