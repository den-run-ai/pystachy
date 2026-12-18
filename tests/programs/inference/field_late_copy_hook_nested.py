# The deep copy of an object holding another whose late field no compiled store assigns (its
# method is generic and uncalled): that field's type, whose __deepcopy__ no copy can run, does not
# make the copy need the order of the outer object's __dict__, as the inner object's own copy skips it


import copy


class Hook:
    def __deepcopy__(self, memo: dict[int, object]) -> "Hook":
        return Hook()


class P:
    def __init__(self) -> None:
        self.n = 1

    def never(self, v):
        self.z = Hook()


class Q:
    def __init__(self, f: bool) -> None:
        if f:
            self.p = P()
            self.k = 2
        else:
            self.k = 3
            self.p = P()


q = copy.deepcopy(Q(True))
print(q.p.n, q.k, hasattr(q.p, "z"))
r = copy.deepcopy(Q(False))
print(r.p.n, r.k, vars(r.p))
