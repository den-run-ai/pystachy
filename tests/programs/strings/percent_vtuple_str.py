# "fmt" % t of a tuple[str, ...]: its items are the arguments, as many as it holds, so one item
# fills one %s and too few or too many raise CPython's TypeError; a tuple that may be None is one
# argument where it is None
def one(args: tuple[str, ...]) -> str:
    try:
        return "<%s>" % args
    except TypeError as e:
        return "TypeError: " + str(e)


def two(args: tuple[str, ...]) -> str:
    try:
        return "%s %s" % args
    except TypeError as e:
        return "TypeError: " + str(e)


def maybe(args: tuple[str, ...] | None) -> str:
    try:
        return "%s" % args
    except TypeError as e:
        return "TypeError: " + str(e)


t1: tuple[str, ...] = ("a",)
t2: tuple[str, ...] = ("a", "b")
t0: tuple[str, ...] = ()
print(one(t1), one(t2), one(t0))
print(two(t1), two(t2), two(t0))
print(maybe(None), maybe(t1), maybe(t2))
