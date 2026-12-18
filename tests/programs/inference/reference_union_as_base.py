# a union of classes' objects where a class that each member derives from is expected: an
# argument, a return value, an annotated local, a field and a container's item take the object
# the union holds, the same object, and None where the union holds none
class Node:
    def __init__(self, n: int) -> None:
        self.n = n

    def who(self) -> str:
        return "Node"


class Mid(Node):
    def who(self) -> str:
        return "Mid"


class A(Mid):
    def who(self) -> str:
        return "A"


class A2(A):
    def who(self) -> str:
        return "A2"


class B(Node):
    def who(self) -> str:
        return "B"


class C(Node):
    def __init__(self, n: int, tag: str) -> None:
        super().__init__(n)
        self.tag = tag

    def who(self) -> str:
        return "C" + self.tag


class Holder:
    def __init__(self, first: A | B) -> None:
        self.item: Node | None = first
        self.items: list[Node] = []

    def add(self, v: A | B | C) -> None:
        self.items.append(v)
        self.item = v


def show(x: Node) -> str:
    return x.who() + str(x.n)


def show_opt(x: Node | None) -> str:
    return "none" if x is None else x.who() + str(x.n)


def pick(k: int) -> A | B | C:
    print("pick", k)
    if k == 0:
        return A(k)
    if k == 1:
        return B(k)
    if k == 2:
        return A2(k)
    return C(k, "!")


def up(v: A | B) -> Node:
    return v


def up_opt(v: A | B | None) -> Node | None:
    return v


def mid(v: A | Mid) -> Mid:
    return v


def same(v: A | B, w: Node) -> bool:
    b: Node = v
    return b is w


def link(holders: list[Holder], items: list[A | B | C]) -> None:
    for h, item in zip(holders, items):
        h.item = item


def main() -> None:
    a = A(10)
    b = B(20)
    print(show(up(a)), show(up(b)), show(up(A2(30))), mid(a).who(), mid(Mid(1)).who())
    print(show_opt(up_opt(a)), show_opt(up_opt(None)), up_opt(None) is None)
    print(same(a, a), same(b, b), same(a, A(10)))
    for k in range(4):
        v = pick(k)
        n: Node = v
        o: Node | None = v
        print(show(v), n.who(), show_opt(o), isinstance(n, Mid), isinstance(n, C))
    h = Holder(a)
    print(show_opt(h.item))
    h.add(b)
    h.add(C(5, "?"))
    h.add(A2(6))
    print([x.who() for x in h.items], show_opt(h.item))
    hs = [Holder(a), Holder(b), Holder(a)]
    link(hs, [C(1, "x"), A2(2), B(3)])
    print([show_opt(x.item) for x in hs])
    d: dict[str, Node] = {}
    for k in range(4):
        d[str(k)] = pick(k)
    print([d[key].who() for key in sorted(d)])
    missing: A | B | None = None
    gone: Node | None = missing
    print(gone is None, show_opt(gone))
    try:
        print(show(up_opt_plain(None)))
    except AttributeError as e:
        print("AttributeError", e)


def up_opt_plain(v: A | B | None) -> Node:
    return v


main()
