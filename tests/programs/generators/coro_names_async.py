# The names of the closed earlier attempt's temporaries are the program's own (#1279's review:
# its async with flag __pys_aw0_hit overwrote such a user local and skipped __aexit__). async
# with and async for here keep their managers and iterators in value nodes, not variables:
# locals of any name keep their values through them, with break, continue and return.
from types import TracebackType


class CM:
    async def __aenter__(self) -> int:
        return 1

    async def __aexit__(self, typ: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None) -> bool:
        print("exit")
        return False


async def run() -> None:
    __pys_aw0_hit = True
    async with CM():
        print("inside", __pys_aw0_hit)
        __pys_aw0_hit = True
    print("after", __pys_aw0_hit)


c = run()
try:
    c.send(None)
except StopIteration:
    pass


class Count:
    def __init__(self, n: int) -> None:
        self.n = n
        self.i = 0

    def __aiter__(self) -> "Count":
        return self

    async def __anext__(self) -> int:
        if self.i >= self.n:
            raise StopAsyncIteration
        self.i += 1
        return self.i


async def loops() -> str:
    __pys_aw0_it = "it"
    __pys_aw0_run = False
    __pys_aw1_val = 0
    async for v in Count(6):
        if v == 2:
            continue
        __pys_aw1_val += v
        if v == 5:
            break
        async with CM() as __pys_aw1_mgr:
            __pys_aw0_run = __pys_aw1_mgr == 1
    else:
        print("not printed")
    print(__pys_aw0_it, __pys_aw0_run, __pys_aw1_val)
    async with CM():
        return __pys_aw0_it + str(__pys_aw1_val)


d = loops()
try:
    d.send(None)
except StopIteration as e:
    print("value", e.value)
