# list() and dict() without arguments make empty containers whose first fill types them, as []
# and {} do: in a function, in module code and in a field.
def squares(n):
    out = list()
    for i in range(n):
        out.append(i * i)
    return out


def tally(words):
    counts = dict()
    for w in words:
        counts[w] = counts.get(w, 0) + 1
    return counts


names = list()
names.append("x")


class Bag:
    def __init__(self):
        self.items = list()
        self.index = dict()

    def add(self, k, v):
        self.items.append(v)
        self.index[k] = v


b = Bag()
b.add("a", 1.5)
print(squares(4), tally(["a", "b", "a"]), names, b.items, b.index)
