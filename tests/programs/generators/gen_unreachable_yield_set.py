# A generator whose only yield cannot run, so that nothing types its items: set() and
# frozenset() of it take the list of them, a list of None, for a set whose elements may be
# None. The typed-IR check must take that list (CPython's test_set, test_instanceWithException:
# the set constructor does not trap its iterator's TypeError).
def baditer():
    raise TypeError
    yield True


def empty():
    return
    yield True


def raised(name: str) -> None:
    try:
        if name == "set":
            set(baditer())
        elif name == "frozenset":
            frozenset(baditer())
        elif name == "list":
            list(baditer())
        elif name == "sorted":
            sorted(baditer())
        else:
            for x in baditer():
                print(x)
        print("no error", name)
    except TypeError:
        print("TypeError", name)


def made() -> None:
    s = set(empty())
    print(len(s), s, None in s)
    f = frozenset(empty())
    print(len(f), f)
    t: set[str | None] = set(empty())
    t.add("a")
    t.add(None)
    print(len(t), None in t, "a" in t)
    u: set[int | None] = set(empty())
    u.add(3)
    print(len(u), None in u, 3 in u)
    print(list(empty()), sorted(empty()))
    for x in empty():
        print(x)


for name in ["set", "frozenset", "list", "sorted", "for"]:
    raised(name)
made()
