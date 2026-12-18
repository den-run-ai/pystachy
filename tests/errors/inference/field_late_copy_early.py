# error: 'P' object has no attribute 'z' (a reflection at
# A field that a generic method assigns first, which a copy of an object compiled before that
# method's store reads as absent: the store then contradicts it, so an error, as before such
# fields were declared; CPython prints 3 3 2.5 False (#118)
import copy


class P:
    def __init__(self) -> None:
        self.n = 3

    def later(self, v):
        self.z = v


p = P()
q = copy.copy(p)
p.later(2.5)
s = copy.copy(p)
print(q.n, s.n, s.z, hasattr(q, "z"))
