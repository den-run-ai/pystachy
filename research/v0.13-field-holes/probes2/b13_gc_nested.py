class Item:
    def __init__(self, n: int):
        self.n = n


class B:
    def __init__(self):
        self.by = {}
        self.refs = [None]


def fill(b: B):
    b.by["key"] = [Item(123)]
    b.refs[0] = Item(456)


def churn():
    s = 0
    for i in range(20000):
        temporary = [Item(i)]
        s += temporary[0].n
    return s


b = B()
fill(b)
print(churn())
print(b.by["key"][0].n)
print(b.refs[0].n)
