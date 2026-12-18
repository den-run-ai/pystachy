# A field that only a generic method the program never calls assigns: copy.copy() and
# copy.deepcopy() of an object copy only the attributes it has, as CPython's do (#118)
import copy


class P:
    def __init__(self) -> None:
        self.n = 3

    def never(self, v):
        self.z = v


p = P()
q = copy.deepcopy(p)
r = copy.copy(p)
print(q.n, r.n)
print(hasattr(q, "z"), hasattr(r, "z"), vars(q), vars(r))
