# Empty container fields filled in functions whose compile is backed out and redone: an untyped
# __init__ (a template), a fill nested three calls deep under a later type change, and a fill
# under an isinstance test of a class tuple. Each container keeps the type of its first fill
# (#118)


class Op:
    def __init__(self, line: int) -> None:
        self.line = line


class A(Op):
    def __init__(self, tag: str, line: int) -> None:
        super().__init__(line)
        self.tag = tag


class B(Op):
    def __init__(self, tag: str, line: int) -> None:
        super().__init__(line)
        self.tag = tag


class C(Op):
    pass


class Box:
    def __init__(self, k):
        self.items = []
        self.tags = {}
        self.k = k


def see(b: Box, op: Op) -> int:
    b.items.append(b.k)
    if isinstance(op, (A, B)):
        b.tags[op.line] = op.tag
    return len(b.tags) * 10 + len(b.items)


def fill3(b):
    n = b.k
    b.items.append(n)
    b.tags[n] = "x"
    n = 2.5
    return n


def fill2(b):
    m = fill3(b)
    m = m + 1
    return m


def fill1(b):
    m = fill2(b)
    m = m + 1
    return m


ops: list[Op] = [A("a", 1), B("b", 2), C(4)]
b = Box(3)
print(see(b, ops[0]), see(b, ops[2]), see(b, ops[1]))
print(fill1(b), b.items, sorted(b.tags.items()), type(b.items[0]).__name__)
