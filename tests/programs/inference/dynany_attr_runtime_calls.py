# pystachy: dynamic-any
# getattr() with run-time names may give any builtin method of a boxed value; calls through Any
# elsewhere in the program still compile (a str's encode() among those methods returns bytes,
# which no Any value holds, so only that case of a call through Any is unsupported)
from typing import Any


def names() -> list[str]:
    return ["upper", "count", "append", "nope"]


def call(f: Any, *args: Any) -> Any:
    return f(*args)


def main() -> None:
    values: list[Any] = ["ab", [1, 2], 3]
    for v in values:
        for n in names():
            m = getattr(v, n, None)
            if m is None:
                print(n, "missing")
            elif n == "upper":
                print(n, m())
            elif n == "count":
                print(n, m(1) if not isinstance(v, str) else m("a"))
            else:
                m(9)
                print(n, v)
    f: Any = len
    print(call(f, values))


main()
