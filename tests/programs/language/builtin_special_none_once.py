# A special method that None defines too, called on a builtin value that may be None, evaluates
# its receiver once; a receiver that a test narrowed is called as its value's; and the result is
# a value like any other: a condition, an operand, a statement whose value is dropped (#2258)
class Box:
    def __init__(self, name: str | None, n: int | None) -> None:
        self.name = name
        self.n = n

    def show(self) -> str:
        return self.name.__repr__() + "/" + self.name.__str__() + "/" + self.n.__str__() + "/" + str(self.n.__bool__())


def get(tag: str, v: int | None) -> int | None:
    print("get", tag)
    return v


def narrowed(x: int | None) -> str:
    if x is not None:
        return x.__repr__() + ":" + str(x.__bool__()) + ":" + str(x.__hash__())
    return x.__repr__() + ":" + str(x.__bool__()) + ":" + str(x.__hash__() == hash(None))


def truth(x: float | None) -> str:
    if x.__bool__():
        return "true"
    return "none" if not x.__bool__() and x is None else "zero"


def leading(xs: list[int | None]) -> int:
    k = 0
    while k < len(xs) and not xs[k].__bool__():
        k += 1
    return k


def dropped(x: int | None, s: str | None, xs: list[int] | None) -> None:
    x.__repr__()
    x.__bool__()
    x.__hash__()
    s.__str__()
    s.__repr__()
    xs.__repr__()
    print("dropped")


def main() -> None:
    print(get("a", 3).__repr__(), get("b", None).__repr__(), get("c", 0).__bool__(), get("d", None).__bool__())
    print(get("e", None).__hash__() == hash(None), get("f", 12).__hash__(), get("g", None).__str__())
    print("yes" if get("h", None).__bool__() else "no", get("i", None).__bool__() or get("j", 4).__bool__())
    print(narrowed(5), narrowed(None), narrowed(0))
    print(truth(1.5), truth(None), truth(0.0), leading([0, None, 0, 3, None]), leading([None]))
    print(Box("a", 1).show(), Box(None, None).show(), Box("", 0).show())
    d = {"k": 1, "z": 0}
    print(d.get("k").__repr__(), d.get("q").__repr__(), d.get("z").__bool__(), d.get("q").__bool__())
    print([v.__repr__() for v in [1, None]], [v for v in [1, None, 0, 2] if v.__bool__()])
    print(d.get("q").__repr__().__len__(), d.get("q").__str__().upper(), f"{d.get('q').__repr__():>6}")
    dropped(None, None, None)
    dropped(1, "s", [1])


main()
