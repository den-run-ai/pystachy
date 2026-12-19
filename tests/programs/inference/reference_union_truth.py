# the truth of a union of classes (A | B, or one | None): None is false, and an object is true
# unless its class says otherwise, with __bool__ or else __len__
class A:
    def __init__(self, n: int) -> None:
        self.n = n

    def go(self) -> int:
        return self.n


class B:
    def __init__(self, n: int) -> None:
        self.n = n

    def go(self) -> int:
        return self.n * 2


class Flag:
    def __init__(self, on: bool) -> None:
        self.on = on

    def __bool__(self) -> bool:
        print("Flag.__bool__")
        return self.on


class Bag:
    def __init__(self, items: list[int]) -> None:
        self.items = items

    def __len__(self) -> int:
        print("Bag.__len__")
        return len(self.items)


class Sub(A):
    def __bool__(self) -> bool:
        print("Sub.__bool__")
        return self.n > 0


class Box:
    def __init__(self, v: A | B | None) -> None:
        self.v = v


def plain(v: A | B | None) -> str:
    if v:
        return "true"
    return "false"


def negated(v: A | B | None) -> str:
    if not v:
        return "false"
    return "true"


def narrowed(v: A | B | None) -> int:
    # (the test leaves A | B: its members' method, and an isinstance() of one)
    if v:
        return v.go() + (100 if isinstance(v, A) else 200)
    return -1


def field(b: Box) -> int:
    if b.v:
        if isinstance(b.v, A):
            return b.v.go()
        return 7
    return -1


def protocols(v: Flag | Bag | A | None) -> str:
    return "true" if v else "false"


def both(v: A | B | None, w: Flag | Bag) -> str:
    # (and, or, bool() and a conditional expression; w is not optional)
    r = "and" if v and w else "-"
    r += " or" if v or w else " -"
    r += " bool" if bool(w) else " -"
    return r


def make(log: list[str], v: A | B | None) -> A | B | None:
    log.append("made")
    return v


def loop(vs: list[A | B | None]) -> int:
    total = 0
    i = 0
    while i < len(vs) and vs[i]:
        i += 1
        total += 1
    return total


print(plain(A(1)), plain(B(1)), plain(None))
print(negated(A(1)), negated(B(1)), negated(None))
print(narrowed(A(3)), narrowed(B(3)), narrowed(None), narrowed(Sub(4)), narrowed(Sub(0)))
print(field(Box(A(3))), field(Box(B(3))), field(Box(None)))
print(protocols(Flag(True)), protocols(Flag(False)), protocols(Bag([1])), protocols(Bag([])), protocols(A(0)), protocols(None))
print(protocols(Sub(1)), protocols(Sub(0)))
print(both(A(1), Flag(True)), "/", both(None, Bag([])), "/", both(None, Flag(True)), "/", both(B(2), Bag([])))
log: list[str] = []
print("yes" if make(log, A(1)) else "no", "yes" if make(log, None) else "no", log)
assert make(log, B(1)), "true"
print(loop([A(1), B(2), None, A(3)]), loop([]), loop([None]))
mixed: list[A | B | None] = [A(1), None, B(0), Sub(0), Sub(2)]
print([1 if v else 0 for v in mixed])
