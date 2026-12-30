# None and another type passed for one parameter of an exception class's __init__ without
# annotations: that type | None, a default None among them, and a class with None
class E(Exception):
    def __init__(self, msg, code=None):
        super().__init__(msg)
        self.code = code


def f(n: int) -> None:
    if n > 1:
        raise E("big", n)
    raise E("small")


for n in [0, 5]:
    try:
        f(n)
    except E as e:
        print(e, e.code, e.code is None, e.args, repr(e))


class Hint(Exception):
    def __init__(self, msg, hint):
        super().__init__(msg)
        self.hint = hint


for h in [None, "try again"]:
    try:
        raise Hint("bad", h)
    except Hint as e:
        print(e, e.hint, e.hint is None)


class Node:
    def __init__(self, name: str) -> None:
        self.name = name


class At(Exception):
    def __init__(self, node, why):
        super().__init__(why)
        self.node = node


def check(n: Node | None) -> None:
    raise At(n, "bad node")


for nd in [Node("a"), None]:
    try:
        check(nd)
    except At as e:
        print(e.node.name if e.node is not None else "-", e)
