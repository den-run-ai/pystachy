# pystachy: python-int
# An __await__ that returns an int is CPython's TypeError as the program runs, also where
# ints promote (the method's result is then a promoting int).


class Wrong:
    def __await__(self) -> int:
        return 5


async def bad_await() -> None:
    await Wrong()


try:
    bad_await().send(None)
except TypeError as e:
    print("TypeError", e)
