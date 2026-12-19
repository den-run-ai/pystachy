# x.__repr__(), x.__str__(), x.__len__(), x.__hash__() and x.__bool__() of a builtin value are
# repr(x), str(x), len(x), hash(x) and bool(x)
class Id:
    def __init__(self, raw: int, name: str | None = None) -> None:
        self.raw = raw
        self.name = name

    def __repr__(self) -> str:
        return self.raw.__repr__()

    def size(self) -> int:
        return self.name.__len__() if self.name is not None else -1


def length(s: str | None) -> int:
    if s is None:
        return -1
    return s.__len__()


def log(tag: str, n: int) -> int:
    print("evaluated", tag)
    return n


def main() -> None:
    n = 5
    f = 2.5
    s = "ab"
    b = True
    xs = [1, 2, 3]
    d = {"k": 1}
    t = (1, "a")
    e = ValueError("bad")
    print(repr(Id(7)), Id(7, "abc").size(), Id(7).size())
    print(n.__repr__(), n.__str__(), f.__repr__(), f.__str__(), b.__repr__(), b.__str__())
    print(s.__repr__(), s.__str__(), s.__len__(), xs.__len__(), d.__len__(), t.__len__(), b"xy".__len__())
    print(xs.__repr__(), d.__str__(), t.__repr__(), e.__str__(), e.__repr__(), b"xy".__repr__())
    print(n.__hash__(), s.__hash__() == hash(s), f.__hash__() == hash(f), b.__hash__(), t.__hash__() == hash(t))
    print(n.__bool__(), (0).__bool__(), f.__bool__(), (0.0).__bool__(), b.__bool__())
    print(length("abc"), length(None), (2**40).__repr__(), (-3).__str__())
    print(None.__repr__(), None.__str__())
    print(log("receiver", 12).__repr__(), [log("item", 1)].__len__())


main()
