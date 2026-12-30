# A class deriving from set that defines __contains__, __len__ or __iter__: in, len() and
# iteration call them, while the set's own operators, methods and set() read its table.
class Odd(set[int]):
    def __contains__(self, x: int) -> bool:
        print("contains", x)
        return x == 1

    def __len__(self) -> int:
        return 100

    def __iter__(self):
        return iter([42])


o = Odd([1, 2, 3])
print(2 in o, 1 in o, 5 not in o, len(o), list(o), sorted(o), [x for x in o])
print(sorted(set(o)), sorted(frozenset(o)), sorted(o | {0}), sorted(o - {1}), sorted({0}.union(o)), sorted(o.copy()))
print(o == {1, 2, 3}, {1, 2, 3} == o, o.issubset({1, 2, 3}), bool(o))
s = {9}
s.update(o)
print(sorted(s))
s |= o
print(sorted(s))
for x in o:
    print("loop", x)
print(sum(o), max(o), tuple(o), sorted(o.union([7])))


class Plain(set[int]):
    pass


p = Plain([1, 2])
p |= {3}
q = p
q &= {1, 3, 4}
print(repr(p), q is p, type(q).__name__)
p -= {1}
p ^= {5, 3}
print(repr(p), repr(q))
