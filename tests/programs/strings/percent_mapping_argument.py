# "fmt" % x where x is no tuple and no str but has __getitem__ (a list, a bytes, a dict, a range,
# a bytearray, an object whose class defines it) is a mapping to CPython: a format without
# conversions then uses none of it, without "not all arguments converted"; a conversion that
# names no key formats x itself.
class G:
    def __getitem__(self, k: str) -> int:
        return 1


def t(label: str, f) -> None:
    try:
        print(label, repr(f()))
    except (TypeError, KeyError, ValueError) as e:
        print(label, type(e).__name__, e)


xs = ["x"]
t("list0", lambda: "a" % xs)
t("list1", lambda: "<%s>" % ["x"])
t("list2", lambda: "%s %s" % ["x"])
t("listpct", lambda: "100%%" % [1])
t("dict0", lambda: "b" % {"k": 1})
t("bytes0", lambda: "c" % b"x")
t("range0", lambda: "d" % range(3))
t("barr0", lambda: "e" % bytearray(b"x"))
t("cls0", lambda: "f" % G())
t("str0", lambda: "g" % "s")
t("int0", lambda: "h" % 5)
t("set0", lambda: "i" % {1})
t("tuple0", lambda: "j" % (1,))
t("tuple_empty", lambda: "k" % ())
