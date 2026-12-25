# min() and max() make all the objects of a generator expression before they compare them, so
# where CPython stops at an item (a __lt__ that raises), the expressions of the later items have
# run (docs/language/compatibility.md). math.fsum() adds each number as it comes
# (tests/programs/numbers/math_fsum_stream.py)
class V:
    def __init__(self, x: int) -> None:
        self.x = x

    def __lt__(self, o: "V") -> bool:
        if self.x == 2:
            raise ValueError("2 < " + str(o.x))
        return self.x < o.x


def mk(x: int) -> V:
    print("mk", x)
    return V(x)


try:
    print(min(mk(x) for x in range(4)).x)
except ValueError as e:
    print("ValueError:", e)
