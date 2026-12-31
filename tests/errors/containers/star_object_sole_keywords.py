# error: * of a Pair as the only positional argument of print(), with keyword arguments that are not constants, is not supported (CPython iterates it after it evaluates them): pass *list(...)
# CPython evaluates sep's value, then runs Pair.__iter__ as it calls print()
class Pair:
    def __iter__(self):
        print("iterating")
        yield 1
        yield 2


def pick() -> str:
    print("sep")
    return "+"


print(*Pair(), sep=pick())
