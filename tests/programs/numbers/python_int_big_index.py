# pystachy: python-int
# A subscript of a builtin sequence by an index past 64 bits raises CPython's IndexError, which
# names the type the index came from, and a bytearray byte past 64 bits its ValueError, the index
# checked first; a sequence that is None raises TypeError before either (#2218).


class Idx:
    def __init__(self, v: int) -> None:
        self.v = v

    def __index__(self) -> int:
        return self.v


class Sub(Idx):
    pass


class Box:
    def __init__(self) -> None:
        self.xs = [1, 2, 3]


def show(tag: str, e: Exception) -> None:
    print(tag, type(e).__name__, e)


def maybe(xs: list[int], keep: bool) -> list[int] | None:
    return xs if keep else None


def fixed(n: int) -> None:
    mixed = (1, "a", 2.5)
    try:
        print(mixed[n])
    except IndexError as e:
        show("fixed tuple", e)
    print(mixed[-1])


def main() -> None:
    for n in [2 ** 80, -(2 ** 80), 2 ** 63, -(2 ** 63) - 1]:
        xs = [1, 2, 3]
        try:
            print(xs[n])
        except IndexError as e:
            show("list get", e)
        try:
            xs[n] = 4
        except IndexError as e:
            show("list set", e)
        try:
            del xs[n]
        except IndexError as e:
            show("list del", e)
        try:
            xs[n] += 1
        except IndexError as e:
            show("list aug", e)
        try:
            print("abc"[n])
        except IndexError as e:
            show("str", e)
        try:
            print(ord("abc"[n]))
        except IndexError as e:
            show("ord", e)
        try:
            print(b"abc"[n])
        except IndexError as e:
            show("bytes", e)
        t = tuple(xs)
        try:
            print(t[n])
        except IndexError as e:
            show("tuple", e)
        fixed(n)
        b = Box()
        try:
            b.xs[n] = 5
        except IndexError as e:
            show("field", e)
        try:
            print(xs[Idx(n)])
        except IndexError as e:
            show("index", e)
        k: Idx = Sub(n)
        try:
            print(xs[k])
        except IndexError as e:
            show("subclass index", e)
        try:
            print(maybe(xs, False)[n])
        except (IndexError, TypeError) as e:
            show("None", e)
        print(xs, maybe(xs, True)[-1], xs[Idx(1)])

        ba = bytearray(b"xyz")
        try:
            print(ba[n])
        except IndexError as e:
            show("bytearray get", e)
        try:
            ba[n] = 1
        except (IndexError, ValueError) as e:
            show("bytearray set", e)
        try:
            ba[0] = n
        except (IndexError, ValueError) as e:
            show("bytearray byte", e)
        try:
            ba[n] = n
        except (IndexError, ValueError) as e:
            show("bytearray both", e)
        try:
            ba[7] = n
        except (IndexError, ValueError) as e:
            show("bytearray byte first", e)
        try:
            del ba[n]
        except IndexError as e:
            show("bytearray del", e)
        try:
            ba[n] += 1
        except (IndexError, ValueError) as e:
            show("bytearray aug", e)
        try:
            ba[0] += n
        except (IndexError, ValueError) as e:
            show("bytearray aug byte", e)
        ba[1] = 66
        ba[-1] += 1
        print(ba, ba[0], ba[-1])


main()
