# error: name '__pys_coro_is' is not defined
# lib/_pystachy_coro.py's static test of a coroutine is its own alone: the program's modules call
# its iscoroutine().
async def answer() -> int:
    return 42


c = answer()
if __pys_coro_is(c):
    print("a coroutine")
c.close()
