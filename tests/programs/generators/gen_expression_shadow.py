# A generator's otherwise unread walrus target needs no enclosing cell.
# The same spelling can belong to an inner function or comprehension.
def parameter() -> int:
    gen = ((x := i) for i in [1])

    def inner(x: int) -> int:
        return x + 1

    print(list(gen))
    return inner(3)


def local() -> int:
    gen = ((x := i) for i in [2])

    def inner() -> int:
        x = 4

        def child() -> int:
            return x + 1

        return child()

    print(list(gen))
    return inner()


def expression() -> list[int]:
    gen = ((x := i) for i in [3])
    inc = lambda x: x + 1
    print(list(gen))
    return [inc(x) for x in [5, 6]]


def captured() -> int:
    x = 1
    gen = ((x := i) for i in [7])

    def inner() -> int:
        return x + 1

    next(gen)
    return inner()


def default() -> int:
    x = 2
    gen = ((x := i) for i in [8])
    next(gen)

    def inner(x: int = x) -> int:
        return x + 1

    return inner()


print(parameter())
print(local())
print(expression())
print(captured())
print(default())
