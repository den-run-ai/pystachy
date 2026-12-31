# f(*it) of an iterator call (enumerate(), zip(), map(), filter(), reversed()): its items are
# taken where the star stands, as a new list, as CPython's call extends its arguments with them;
# arguments after it run after its items are taken (a generator expression's star, a generator,
# beside them as before)
def show(*xs: str) -> str:
    return " ".join(xs)


def pair(a: tuple[int, str], b: tuple[int, str]) -> str:
    return f"{a[1]}{a[0]} {b[1]}{b[0]}"


def note(s: str) -> str:
    print("eval", s)
    return s


def loud(s: str) -> str:
    print("item", s)
    return s.upper()


def joined(*xs: str, sep: str = "-") -> str:
    return sep.join(xs)


names = ["a", "b"]
print(pair(*enumerate(names)))
print(pair(*zip([1, 2], names)))
print(show(*map(str.upper, names)))
print(show(*filter(lambda s: s != "a", names)))
print(show(*reversed(names)))
print(show(*(s * 2 for s in ["ab", "c"])), show(*map(str, [1, 2, 3])))
print(show(note("first"), *map(loud, names), note("last")))
print(show(*map(str.upper, names), *reversed(names)))
print(joined(*map(str.upper, names), sep="+"))
print(*enumerate(names))
print(*zip(names, [1, 2]), sep=" | ")
print(*map(loud, names), sep=", ")
print(max(*map(len, ["aa", "b", "ccc"])), min(*(len(s) for s in ["aa", "b"])))
empty: list[str] = []
print(show(*map(str.upper, empty)), "|")
print(joined(*(loud(s) for s in names), sep=note("+")))
