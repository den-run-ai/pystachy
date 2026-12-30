# Objects of set and frozenset subclasses under collection: an object begins with its set's
# header (the pointers to its key, hash and big-int arrays), and its own fields follow, so the
# collector must keep the arrays, the strs in them and the fields alive through the one
# pointer, and growth (a new table) must never write over the fields.


class Owner:
    def __init__(self, name: str) -> None:
        self.name = name
        self.parts: list[str] = [name + ".a", name + ".b"]


class Names(set[str]):
    def __init__(self, tag: str) -> None:
        super().__init__()
        self.tag = tag
        self.order: list[str] = []
        self.owner = Owner(tag)

    def put(self, key: str) -> None:
        self.add(self.tag + "/" + key)
        self.order.append(key)

    def check(self) -> bool:
        if self.owner.name != self.tag or self.owner.parts[1] != self.tag + ".b":
            return False
        return sorted(self) == sorted(self.tag + "/" + k for k in self.order)


class Words(set[str]):
    # (no fields of its own: only the header's words keep the key array, and the strs in it,
    # alive; were the object's memory not scanned, the collector would free them)
    def joined(self) -> str:
        return "/".join(sorted(self))


class Frozen(frozenset[str]):
    def first(self) -> str:
        return min(self)


def churn(n: int) -> int:
    junk = 0
    for i in range(n):
        junk += len([str(i), str(i + 1), "x" * (i % 7)])
    return junk


names: list[Names] = []
for n in range(40):
    s = Names("n" + str(n))
    for i in range(n % 13):
        s.put(str(i) + "k")
        churn(3)
    names.append(s)
    churn(20)
print(all(s.check() for s in names), sum(len(s) for s in names))

# grow past the first table, empty, and grow again
for n in range(0, 40, 7):
    s = names[n]
    for i in range(30):
        s.put("g" + str(i))
    churn(50)
    ok = s.check()
    while len(s) > 0:
        s.pop()
    s.order = []
    churn(50)
    ok = ok and s.check() and len(s) == 0
    for i in range(3):
        s.put("h" + str(i))
    s.update(["extra" + str(n)])
    s.order.append("")
    s.discard(s.tag + "/")
    s.order.pop()
    churn(50)
    print(n, ok, len(s), s.owner.parts[0], "extra" + str(n) in s)

ws: list[Words] = []
for n in range(60):
    w = Words()
    for i in range(n % 7 + 1):
        w.add("w" + str(n) + "." + str(i))
    churn(10)
    ws.append(w)
churn(3000)
print(len(ws), ws[59].joined(), ws[13].joined(), sum(len(w) for w in ws))

fs: list[Frozen] = []
for n in range(50):
    fs.append(Frozen(["f" + str(n) + "." + str(i) for i in range(n % 5 + 1)]))
    churn(10)
churn(3000)
print(len(fs), fs[49].first(), sorted(fs[23]), sum(len(f) for f in fs), all(f.first() == "f" + str(n) + ".0" for n, f in enumerate(fs)))
