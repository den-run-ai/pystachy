# "fmt" % t of a tuple of class objects: each conversion runs its item's __str__ before the next
# checks that one is left, as CPython formats them, and %% takes no item
class C:
    def __init__(self, n: int) -> None:
        self.n = n

    def __str__(self) -> str:
        print("str", self.n)
        return "C" + str(self.n)


def lit2(t: tuple[C, ...]) -> str:
    try:
        return "%s-%s" % t
    except TypeError as e:
        return "TypeError: " + str(e)


def pct(t: tuple[int, ...]) -> str:
    try:
        return "%d%% of %d" % t
    except TypeError as e:
        return "TypeError: " + str(e)


def empty(t: tuple[str, ...]) -> str:
    try:
        return "plain" % t
    except TypeError as e:
        return "TypeError: " + str(e)


cs: tuple[C, ...] = (C(1),)
print(lit2(cs))
cs3: tuple[C, ...] = (C(1), C(2), C(3))
print(lit2(cs3))
print(pct((50, 7)), pct((50,)), pct((1, 2, 3)))
print(empty(()), empty(("x",)))
