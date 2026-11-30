# pystachy: dynamic-any
# close() of a generator held in Any gives, as CPython 3.13 does, what the generator returns where
# close() resumed it in a try and it returned, and None where it had not started, had finished,
# was suspended where nothing catches GeneratorExit, or let GeneratorExit end it (also through a
# finally block). Generator functions of one type with different return types each give theirs.
from typing import Any, Generator


def caught() -> Generator[int, None, int | None]:
    try:
        yield 1
    except GeneratorExit:
        return 42
    return None


def worded() -> Generator[int, None, str]:
    try:
        yield 2
    except GeneratorExit:
        return "bye"
    return "end"


def quiet() -> Generator[int, None, int | None]:
    try:
        yield 3
    except GeneratorExit:
        return None
    return 5


def through_finally() -> Generator[int, None, int]:
    try:
        yield 4
    finally:
        print("finally")
    return 7


def plain() -> Generator[int, None, None]:
    yield 5


a: Any = caught()
next(a)
print(a.close(), a.close())
fresh: Any = caught()
print(fresh.close())
w: Any = worded()
next(w)
print(w.close())
q: Any = quiet()
next(q)
print(q.close())
t: Any = through_finally()
next(t)
print(t.close())
p: Any = plain()
next(p)
print(p.close())
s: Any = caught()
next(s)
s.close()
print("statement", s.close())
