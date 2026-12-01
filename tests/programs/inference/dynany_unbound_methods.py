# pystachy: dynamic-any
# str's and dict's methods called unbound with an Any receiver (key=str.lower over Any items,
# str.replace(x, ...), dict.get(d, k)): the arguments are evaluated first, then the receiver must
# be a str (a dict), else CPython's TypeError, and the method is the str's (dict's) own
from typing import Any


class Lower:
    def lower(self) -> str:
        return "object's own lower"


def arg(x: Any) -> Any:
    print("arg", x)
    return x


def attempt(what: str, f: Any) -> None:
    try:
        print(what, f())
    except TypeError as e:
        print(what, "TypeError:", e)


xs: Any = ["b", "A", "c"]
ys: list[Any] = ["Banana", "apple", "Cherry"]
print(sorted(xs, key=str.lower), sorted(ys, key=str.lower, reverse=True), max(ys, key=str.upper), min(xs, key=str.casefold))
s: Any = "a-b-c"
d: Any = {"k": 1}
print(str.replace(s, arg("-"), arg("+")), str.split(s, "-", 1), str.upper(s))
print(dict.get(d, "k"), dict.get(d, "x", arg(0)), dict.setdefault(d, "y", 2), d)
n: Any = 5
o: Any = Lower()
attempt("int", lambda: str.lower(n))
attempt("object", lambda: str.lower(o))
attempt("args first", lambda: str.replace(n, arg("a"), arg("b")))
attempt("dict of str", lambda: dict.get(s, arg("k")))
attempt("mixed key", lambda: sorted(["a", 1], key=str.lower))
