# error: name '__pys_coro_peek' is not defined
# lib/_pystachy_coro.py's peek primitive is its own alone: the program's modules call its peek().
async def answer() -> int:
    return 42


c = answer()
print(__pys_coro_peek(c))
