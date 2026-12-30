# error: name '__pys_coro_step' is not defined
# The step primitives are lib/_pystachy_coro.py's alone: the program's modules call its step(),
# throw() and result().
async def answer() -> int:
    return 42


c = answer()
print(__pys_coro_step(c))
