# a key whose __eq__ stores the key being stored, while the store's lookup compares an entry
# past a hole of its probes: the __eq__'s store takes that hole, and the lookup, which starts
# again only where the table or the entry it compared changed, goes on to an empty slot and
# stores the key a second time, as CPython's dict does. Lookups then find the entry in the hole;
# del removes that one and leaves the other. The same through setdefault, and through a set,
# whose add starts again on the same changes


class K:
    def __init__(self, h: int, name: str) -> None:
        self.h = h
        self.name = name

    def __hash__(self) -> int:
        return self.h

    def __eq__(self, other: object) -> bool:
        global armed
        if armed != "":
            how = armed
            armed = ""
            if how == "set":
                d[x] = 5
            elif how == "setdefault":
                d.setdefault(x, 6)
            else:
                s.add(x)
        return isinstance(other, K) and self.name == other.name

    def __repr__(self) -> str:
        return self.name


armed = ""
x = K(1, "x")
d: dict[K, int] = {}
s: set[K] = set()


def table() -> None:
    # a and b share the first slots of their probes; deleting a leaves a hole before b
    global d
    a = K(1, "a")
    d = {a: 1, K(1, "b"): 2}
    del d[a]


for how in ["set", "setdefault"]:
    table()
    armed = how
    if how == "set":
        d[x] = 7
    else:
        print(d.setdefault(x, 8))
    print(how, d, len(d), list(d.values()), d[x], x in d, d.get(x, -1))
    del d[x]
    print(how, d, len(d), d.get(x, -1), x in d)
    d[x] = 9
    print(how, d, len(d))

a = K(1, "a")
s = {a, K(1, "b")}
s.discard(a)
armed = "add"
s.add(x)
print(sorted([repr(e) for e in s]), len(s), x in s)
s.discard(x)
print(sorted([repr(e) for e in s]), len(s), x in s)
