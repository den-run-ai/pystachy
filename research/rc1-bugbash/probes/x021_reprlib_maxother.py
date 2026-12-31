import reprlib
r = reprlib.Repr(maxother=8)

class Long:
    def __repr__(self) -> str:
        return "Long" + "x" * 20

print(r.repr(Long()), reprlib.repr(frozenset([1])), reprlib.repr(b"x" * 50))
