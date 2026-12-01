# pystachy: dynamic-any
# A builtin class held in Any (int, type(x), a registry's value) is called as typed code calls
# it, with its Any arguments: CPython's conversion and its errors
from typing import Any


class Celsius:
    def __init__(self, deg: Any) -> None:
        self.deg = deg

    def __repr__(self) -> str:
        return f"Celsius({self.deg})"


def convert(kind: Any, text: Any) -> Any:
    return kind(text)


def same_type(template: Any, value: Any) -> Any:
    # type(x)(v): a value of the type another one has
    return type(template)(value)


def main() -> None:
    conv: Any = int
    sample: Any = Celsius(0)  # (a class of the program is called through Any where its objects are boxed)
    print(sample)
    print(conv("12") + 1, conv(), conv(7.9), conv(True), conv("  -3 "))
    for kind in [int, float, str, bool, Celsius]:
        print(kind.__name__, convert(kind, 3))
    print(same_type(1.5, "2.25"), same_type("s", 42), same_type(True, ""), same_type(0, "-7"))
    print(same_type([], "ab"), same_type((), [1, 2]), same_type({}, [("k", 1)]))
    empty: list[Any] = [type(v)() for v in [0, 0.0, "", False, [], (), {}]]
    print(empty)
    meta: Any = type
    print(meta(3), meta("x") is str, meta(meta(1)))
    table: dict[str, Any] = {"n": int, "x": float, "s": str}
    row = {"n": "5", "x": "2.5", "s": "five"}
    print({k: table[k](v) for k, v in row.items()})
    for bad in ["x", "1.5", None]:
        try:
            print(conv(bad))
        except (ValueError, TypeError) as e:
            print(type(e).__name__, e)


main()
