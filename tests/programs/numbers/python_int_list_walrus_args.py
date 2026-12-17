# pystachy: python-int
# Arguments of a list[int]'s append(), insert(), pop(), index(), count() and remove() that read a
# name a := of the arguments binds, in a module whose ints promote (#1381): the arguments are
# evaluated in order, and a value past 64 bits is stored and found as one.


def g(s: str, out: list[int]) -> None:
    out.append(len((t := s + "x")) + len(t))
    out.insert(0, (n := len(s)) + n)
    out.append((b := 2**70 + len(s)) + b)
    out.insert((i := 1) + i, (c := 2**65) - c + 7)
    print(out, t, n, b, i, c)


g("ab", [])


def h(xs: list[int]) -> None:
    xs.append(sum([(y := x) for x in range(4)]) + y)
    print(xs.pop((j := 0) + j), xs, y, j)
    try:
        xs.insert(0, (p := 10**30) // p + (q := 1) + q)
        xs.pop((k := 5) + k)
    except IndexError as e:
        print("IndexError", e, xs, p, q, k)


h([])


class Bag:
    def __init__(self) -> None:
        self.xs: list[int] = []

    def add(self, s: str) -> None:
        for _ in range(2):
            self.xs.append((m := len(s)) * m)


bag = Bag()
bag.add("abc")
print(bag.xs)

zs: list[int] = [5, 6, 7, 2**70]
print(zs.pop((a := 1) + a), zs.index((v := 5) + v - 5), zs.count((w := 6) * 1 + w - w))
zs.remove((r := 2**70) + r - r)
print(zs, a, v, w, r)
