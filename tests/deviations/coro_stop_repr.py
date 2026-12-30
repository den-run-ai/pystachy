# Documented deviation (#490): the StopIteration that send() or throw() raises as a coroutine
# returns a value other than a number, a bool or a str shows no value: str(e) is "" and repr(e)
# "StopIteration()", where CPython's shows str() and repr() of the value, which may run code of
# the program's (__str__, __repr__) that CPython runs only where the program asks for it. Its
# value, e.value, is the coroutine's (coroutines.stop_pattern), and a number's, a bool's or a
# str's StopIteration shows it as CPython's does.
async def items() -> list[int]:
    return [1, 2]


async def count() -> int:
    return 3


c = items()
try:
    c.send(None)
except StopIteration as e:
    print(repr(e), str(e) == "", e.value)
d = count()
try:
    d.send(None)
except StopIteration as e:
    print(repr(e), str(e), e.value)
