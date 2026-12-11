# An object looked up among a dict's native int keys (#2060) is compared by __eq__ once with each
# key of its hash, in the keys' order. CPython's probes can visit a key's slot more than once and
# call __eq__ again: here hash(-1) is -2, and CPython calls Q.__eq__ with -1 13 times before
# it finds no key ("False 13"), where this prints "False 1".


class Q:
    def __init__(self) -> None:
        self.n = 0

    def __eq__(self, other: object) -> bool:
        self.n += 1
        return False

    def __hash__(self) -> int:
        return -2


d: dict[int, int] = {-1: 0}
t = Q()
q: object = t
print(q in d, t.n)
