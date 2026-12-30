# Documented deviation: a coroutine that is never awaited, nor started with send() or throw(),
# is dropped silently. CPython writes "RuntimeWarning: coroutine 'answer' was never awaited" to
# stderr as the coroutine object goes (here at del, and as the program ends); Pystachy finalizes
# no coroutine (as no generator, gen_finalization.py) and writes nothing.
async def answer() -> int:
    return 42


c = answer()
del c
answer()
print("end")
