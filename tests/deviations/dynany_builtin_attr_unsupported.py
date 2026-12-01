# pystachy: dynamic-any
# Documented deviation: a builtin value held in Any gives an attribute its type has in CPython 3.13
# only where Pystachy compiles it (its methods' bound methods, a number's parts). Another name its
# type has raises NotImplementedError when it is read or called, where CPython gives the attribute:
# never the AttributeError of a missing name, which getattr()'s default or an except AttributeError
# would take for CPython's answer (#1807). hasattr() answers as CPython's does, and a name the
# type lacks still raises AttributeError.
from typing import Any


def one() -> int:
    return 1


def attempt(what: str, v: Any) -> None:
    try:
        if what == "read":
            print(v.conjugate)
        elif what == "call":
            print(v.conjugate())
        elif what == "call-arg":
            print(v.to_bytes(one(), "big"))
        elif what == "default":
            print(getattr(v, "__abs__", "default"))
        elif what == "dunder-call":
            print(v.__abs__())
        elif what == "str":
            print(v.translate({}))
        elif what == "missing":
            print(getattr(v, "nosuch", "default"), v.real, v.bit_length())
        print(what, "ran")
    except NotImplementedError as e:
        print(what, "NotImplementedError:", e)
    except AttributeError as e:
        print(what, "AttributeError:", e)


n: Any = 7
s: Any = "ab"
print(hasattr(n, "conjugate"), hasattr(n, "__abs__"), hasattr(s, "translate"), hasattr(n, "nosuch"))
for what in ["read", "call", "call-arg", "default", "dunder-call", "missing"]:
    attempt(what, n)
attempt("str", s)
attempt("read", 1.5)
attempt("read", True)
