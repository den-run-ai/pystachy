# pystachy: dynamic-any
# hasattr(), getattr() and setattr() of an Any object with a name only the run time knows (from
# a list, or held in Any): the attribute that name is, as the literal name's lookup through Any
# gives it, CPython's AttributeError (getattr()'s default, hasattr()'s False) for a name no
# object has, and its TypeError for a name that is no str
from typing import Any


class Config:
    kind = "config"

    def __init__(self, port: int) -> None:
        self.port = port
        self.host = "localhost"

    def url(self) -> str:
        return f"http://{self.host}:{self.port}"

    @property
    def secure(self) -> bool:
        return self.port == 443

    @property
    def broken(self) -> int:
        raise AttributeError("not computed")

    @staticmethod
    def make(port: int) -> "Config":
        return Config(port)


class Point:
    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y


def names() -> list[str]:
    return ["port", "host", "url", "secure", "broken", "kind", "make", "x", "missing", "__class__"]


def report(o: Any) -> None:
    for n in names():
        v = getattr(o, n, "-")
        print(n, hasattr(o, n), "callable" if callable(v) else v)


def main() -> None:
    c: Any = Config(8080)
    p: Any = Point(1, 2)
    report(c)
    report(p)
    for n in ["port", "host"]:
        setattr(c, n, getattr(c, n) * 2)
    print(c.port, c.host, getattr(c, "url")())
    fields: Any = ["x", "y"]
    for f in fields:
        setattr(p, f, getattr(p, f) + 10)
        print(f, getattr(p, f), f"{getattr(p, f)}")
    print({f: getattr(p, f) for f in fields})
    cls: Any = Config
    print(getattr(cls, "kind"), getattr(cls, "make")(443).secure)
    text: Any = "Hello"
    for m in ["upper", "lower", "swapcase"]:
        print(m, getattr(text, m)(), hasattr(text, m))
    items: Any = [3, 1, 2]
    getattr(items, "sort")()
    getattr(items, "append")(0)
    table: Any = {"k": 1}
    print(items, hasattr(items, "keys"), hasattr(table, "keys"), getattr(table, "get")("k"))
    for o in [c, p, cls]:
        for bad in ["missing", "port2"]:
            try:
                print(getattr(o, bad))
            except AttributeError as e:
                print("AttributeError", e)
    for name in [3, None]:
        held: Any = name
        try:
            print(hasattr(c, held))
        except TypeError as e:
            print("TypeError", e)


main()
