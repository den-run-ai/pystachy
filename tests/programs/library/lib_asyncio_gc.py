# Tasks whose results are on the heap (lists, strings, objects), read again after many
# allocations: each task keeps its coroutine's result (lib/_pystachy_coro.py's peek) as CPython's
# task keeps its _result.
import asyncio


class Box:
    def __init__(self, items: list[int]) -> None:
        self.items = items


async def make_list(n: int) -> list[int]:
    await asyncio.sleep(0)
    return [i * n for i in range(50)]


async def make_text(n: int) -> str:
    await asyncio.sleep(0)
    return "-".join(str(i) for i in range(n))


async def make_box(n: int) -> Box:
    await asyncio.sleep(0)
    return Box([n] * 20)


def churn() -> int:
    total = 0
    for i in range(3000):
        xs = [str(i)] * 10
        total += len(xs) + len({i: xs})
    return total


async def main() -> None:
    a = asyncio.create_task(make_list(3))
    b = asyncio.create_task(make_text(30))
    c = asyncio.create_task(make_box(7))
    lists = await asyncio.gather(make_list(1), make_list(2))
    await a
    await b
    await c
    print(churn())
    print(sum(a.result()), len(b.result()), sum(c.result().items), [sum(x) for x in lists])
    print(churn())
    print(a.result()[-1], b.result()[:9], c.result().items[:3])


asyncio.run(main())
