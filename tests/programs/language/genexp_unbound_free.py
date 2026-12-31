# A generator expression has its own scope (#285): where its element, a condition or a later clause
# reads an unbound variable of the function around it, CPython raises NameError for a free
# variable; its first iterable is read in the function's scope, and a list comprehension's
# clauses are inlined there (PEP 709), so both raise UnboundLocalError
import sys


def show(label: str, f) -> None:
    try:
        print(label, f())
    except UnboundLocalError as e:
        print(label, "UnboundLocalError", e)
    except NameError as e:
        print(label, "NameError", e)


def element() -> int:
    if len(sys.argv) > 5:
        x = 1
    return sum(x + i for i in range(3))


def condition() -> bool:
    if len(sys.argv) > 5:
        x = 1
    return any(i for i in range(3) if i > x)


def later_clause() -> list[int]:
    if len(sys.argv) > 5:
        xs = [1]
    return list(i + j for i in range(2) for j in xs)


def nested() -> int:
    if len(sys.argv) > 5:
        x = 1
    return sum(sum(x for j in range(i)) for i in range(3))


def first_iterable() -> int:
    if len(sys.argv) > 5:
        xs = [1]
    return sum(i for i in xs)


def comprehension() -> list[int]:
    if len(sys.argv) > 5:
        x = 1
    return [x + i for i in range(3)]


def bound() -> int:
    x = 2
    return sum(x + i for i in range(3))


show("element", element)
show("condition", condition)
show("later_clause", later_clause)
show("nested", nested)
show("first_iterable", first_iterable)
show("comprehension", comprehension)
show("bound", bound)
