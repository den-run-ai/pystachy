# sep and maxsplit of split() and rsplit(), keepends of splitlines() and tabsize of expandtabs() given
# by name, in the order of the parameters: each is evaluated once, in source order
def show(tag: str, n: int) -> int:
    print("evaluated", tag)
    return n


def sep_of(tag: str, s: str) -> str:
    print("evaluated", tag)
    return s


def main() -> None:
    s = "a.b.c.d"
    w = " a  b c "
    print(s.rsplit(".", maxsplit=1), s.split(".", maxsplit=2), s.split(sep="."), s.rsplit(sep=".", maxsplit=1))
    print(w.split(maxsplit=1), w.rsplit(maxsplit=1), w.split(sep=None), w.split(sep=None, maxsplit=1))
    print(s.split(sep=sep_of("sep", "."), maxsplit=show("maxsplit", 1)))
    print(s.split(sep_of("sep", "."), maxsplit=show("maxsplit", 0)), s.split(".", maxsplit=-1))
    print("a\nb\r\nc".splitlines(keepends=True), "a\nb".splitlines(keepends=False))
    print("a\tb".expandtabs(tabsize=4), "a\tb".expandtabs(tabsize=0), len("\t".expandtabs(tabsize=show("tabsize", 3))))
    b = b"a.b.c.d"
    print(b.rsplit(b".", maxsplit=1), b.split(sep=b"."), b.split(sep=b".", maxsplit=2), b" a  b ".split(maxsplit=1))
    print(b"a\nb\r\nc".splitlines(keepends=True))
    k = 2
    parts = s.split(".", maxsplit=k)
    head, tail = s.rsplit(".", maxsplit=1)
    print(parts, head, tail, [x.split(sep="=", maxsplit=1) for x in ["k=v=w", "novalue"]])
    try:
        print(s.split(sep="", maxsplit=1))
    except ValueError as e:
        print("ValueError", e)


main()
