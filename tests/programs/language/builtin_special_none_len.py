# None defines __repr__() but no __len__(): on a builtin value that may be None, x.__repr__()
# answers for None, and x.__len__(), like any other method, raises CPython's AttributeError
# there, before the call's arguments are evaluated (#2258)
def log(tag: str) -> str:
    print("argument", tag)
    return tag


def length(x: list[int] | None) -> str:
    try:
        return x.__repr__() + " has " + str(x.__len__())
    except AttributeError as e:
        return "AttributeError: " + str(e)


def lengths(s: str | None, b: bytes | None, d: dict[str, int] | None, t: tuple[int, int] | None, v: tuple[int, ...] | None) -> None:
    for k in range(5):
        try:
            if k == 0:
                print(s.__len__())
            elif k == 1:
                print(b.__len__())
            elif k == 2:
                print(d.__len__())
            elif k == 3:
                print(t.__len__())
            else:
                print(v.__len__())
        except AttributeError as e:
            print("AttributeError:", e)


def others(s: str | None, xs: list[str] | None) -> None:
    try:
        print(s.upper())
    except AttributeError as e:
        print("AttributeError:", e)
    try:
        print(s.replace("a", log("replace")))
    except AttributeError as e:
        print("AttributeError:", e)
    try:
        xs.append(log("append"))
        print(xs)
    except AttributeError as e:
        print("AttributeError:", e)


print(length([1, 2]), length(None), length([]), sep="; ")
lengths("ab", b"abc", {"k": 1}, (1, 2), (1, 2, 3))
lengths(None, None, None, None, None)
others("abc", ["x"])
others(None, None)
