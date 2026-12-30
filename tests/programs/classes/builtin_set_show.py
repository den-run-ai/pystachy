# str() and repr() of objects of classes deriving from set or frozenset: CPython's set repr
# names the class, Name({...}) or Name(), unless the class defines __repr__; str() calls the
# class's __str__ where it defines one, else repr(), also inside containers and f-strings.
class Plain(set[int]):
    pass


class Shown(set[int]):
    def __str__(self) -> str:
        return f"Shown of {len(self)}"


class Told(frozenset[int]):
    def __repr__(self) -> str:
        return f"Told<{sorted(self)}>"


class Empty(frozenset[int]):
    pass


p = Plain([2, 1])
s = Shown([3])
t = Told([5, 4])
e = Empty()
print(repr(p), str(p), repr(Plain()), str(Plain()))
print(repr(s), str(s), f"{s} {s!r}", repr(Shown()), str(Shown()))
print(repr(t), str(t), f"{t}", repr(Told()))
print(repr(e), str(e), repr(Empty([7])), bool(e), len(e), e == frozenset(), e == {7} - {7})
print([p, Plain()], (s,), {"t": t}, [e])
print("%s %r" % (s, s), "{} {!r}".format(t, p))
