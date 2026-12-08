# isinstance() of an object of a class in a hierarchy, an enum member or an optional object, and
# a second argument that is no type, None or another constant, alone or in a (nested) tuple:
# CPython's TypeError where its test reaches that item, not False (#1956)
from enum import Enum


class A:
    pass


class B(A):
    pass


class C:
    pass


class Color(Enum):
    RED = 1


def t(label: str, f) -> None:
    try:
        print(label, f())
    except TypeError as e:
        print(label, "TypeError", e)


def main() -> None:
    a: A = B()
    n: A | None = None
    m: A | None = B()
    t("a3", lambda: isinstance(a, 3))
    t("astr", lambda: isinstance(a, "A"))
    t("aNone", lambda: isinstance(a, None))
    t("afloat", lambda: isinstance(a, 1.5))
    t("aneg", lambda: isinstance(a, -2))
    t("aTrue", lambda: isinstance(a, True))
    t("atN", lambda: isinstance(a, (C, None)))
    t("atNh", lambda: isinstance(a, (B, None)))
    t("at3", lambda: isinstance(a, (C, 3)))
    t("at3h", lambda: isinstance(a, (A, 3)))
    t("a3t", lambda: isinstance(a, (3, B)))
    t("aNt", lambda: isinstance(a, (None, B)))
    t("anest", lambda: isinstance(a, (C, (A, 3))))
    t("anest2", lambda: isinstance(a, (C, (3, A))))
    t("anest3", lambda: isinstance(a, ((C,), B, 3)))
    t("e3", lambda: isinstance(Color.RED, 3))
    t("etN", lambda: isinstance(Color.RED, (Color, None)))
    t("eNt", lambda: isinstance(Color.RED, (None, Color)))
    t("n3", lambda: isinstance(n, 3))
    t("nNone", lambda: isinstance(n, None))
    t("ntNh", lambda: isinstance(n, (object, None)))
    t("n3t", lambda: isinstance(n, (3, object)))
    t("m3", lambda: isinstance(m, 3))
    t("mtNh", lambda: isinstance(m, (B, None)))
    t("ok", lambda: isinstance(a, (C, B)))
    order: list[str] = []

    def side() -> A:
        order.append("x")
        return a

    t("order", lambda: isinstance(side(), 3))
    print(order)


main()
