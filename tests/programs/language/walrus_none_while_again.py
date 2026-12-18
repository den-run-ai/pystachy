# A while test that reads a parameter passed None before a := in the test gives it a value
# reads None on the first pass and that value on the later ones, which run a second copy of
# the test, compiled where the parameter has its type. (What that copy cannot type is rejected:
# tests/errors/language/walrus_none_while_*.py.)
def read(p=None) -> None:
    n = 0
    while [print(p), (p := n + 1)] and n < 2:
        n += 1
    print("read", p)


def tested(p=None) -> None:
    n = 0
    while (p is None or p < 3) and (p := n + 1):
        n += 1
    print("tested", p, n)


def second(p=None, q=None) -> None:
    n = 0
    while [(p := n + 1), print(p, q), (q := n)] and n < 2:
        n += 1
    print("second", p, q)


def continued(p=None) -> None:
    # a continue goes on to the second copy, though the body ends in a break
    n = 0
    while [print(p), (p := n + 1)] and n < 2:
        n += 1
        if n < 2:
            continue
        break
    print("continued", p)


def smallest(p=None) -> None:
    # 5e-324 is the smallest float above 0.0, so the read runs
    n = 0
    while [print(p) if 5e-324 else 0, (p := n + 1)] and n < 2:
        n += 1
    print("smallest", p)


def generator(p=None):
    n = 0
    while [print(p), (p := n + 1)] and n < 2:
        n += 1
        yield p


def consumed(p=None) -> None:
    n = 0
    while (list(print(p) for i in range(1) if True), (p := n + 1)) and n < 2:
        n += 1
    print("consumed", p)


def condition(p=None) -> None:
    n = 0
    while (n < 2) if [print(p), (p := n + 1)] else False:
        n += 1
    print("condition", p)


def consume(x, y):
    return 0


def keyword(p=None) -> None:
    # the positional argument runs before the keyword one
    n = 0
    while [consume(print(p), y=(p := n + 1)), n][0] == 0 and n < 2:
        n += 1
    print("keyword", p)


def literal(p=None) -> None:
    n = 0
    while [True and print(p), print(p) if not False else 0, (p := n + 1)] and n < 2:
        n += 1
    print("literal", p)


def pop(xs: list[int]) -> int | None:
    return xs.pop() if xs else None


def optional(xs: list[int], p=None) -> None:
    # the value is an int or None: the second copy reads either
    seen = 0
    while [print("was", p), (p := pop(xs))][1] is not None:
        seen += p
        if p == 2:
            continue
        try:
            if p == 3:
                continue
            print("mid", p)
        finally:
            print("finally", p)
    else:
        print("else", p)
    print("optional", p, seen)


def leaves(xs: list[int], p=None):
    while [print("was", p), (p := pop(xs))][1] is not None:
        if p == 3:
            break
        yield p
    else:
        print("else")
    yield -1


def words(xs, p=None):
    out = []
    while (p is None or p != "c") and (p := xs.pop(0)):
        out.append(p)
    return out


def copied(p=None) -> None:
    # another variable that the test binds to it holds None, then its values
    n = 0
    while [(m := p), (p := n + 1)] and n < 2:
        print("body", m)
        n += 1
    print("copied", m, p)


def closures(p=None) -> None:
    n = 0
    while ([p for i in range(2)], list(p for i in range(2)), {i: p for i in range(1)}, print(p), (p := n + 1), (lambda: p)(), sum(p for i in range(2))) and n < 2:
        n += 1
        g = lambda: p + n
        print("body", g(), [p + i for i in range(2)])
    else:
        print("else", p)
    print("closures", p)


class Box:
    def __init__(self) -> None:
        self.x: int | None = 1
        self.k = 0

    def step(self) -> None:
        self.k += 1
        self.x = None if self.k >= 3 else self.k * 10

    def run(self, p=None):
        n = 0
        while (p is None or p < 3) and (p := n + 1):
            n += 1
        return (p, n)


def narrowed(b: Box, p=None) -> None:
    # the body reads the attribute that the copy of the test before it read
    n = 0
    while [print(p), (p := n + 1)] and b.x is not None and n < 5:
        n += 1
        b.step()
        if n == 1:
            continue
        print("body", b.x)
    print("narrowed", p, b.x)


def kept(b: Box, p=None) -> None:
    n = 0
    while [print(p), (p := n + 1)] and b.x is not None and n < 5:
        print("body", b.x + 1)
        n += 1
        b.step()
    print("kept", p, b.x)


def either(p=None) -> None:
    # each branch of the body leaves, so the test runs once: its second pass would store a str
    n = 0
    while [print("was", p), (p := (str(p) + "!" if p is not None else 0))] and n < 3:
        print("body", p)
        if n == 0:
            break
        else:
            return
    print("either", p)


read()
tested()
second()
continued()
smallest()
print(list(generator()))
consumed()
condition()
keyword()
literal()
optional([4, 3, 2, 1])
print(list(leaves([4, 3, 2, 1])))
print(list(leaves([2, 1])))
print(words(["a", "b", "c", "d"]))
copied()
closures()
print(Box().run())
narrowed(Box())
kept(Box())
either()
