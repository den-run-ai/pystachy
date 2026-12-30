# Methods without a return annotation that call themselves before their base case returns.
class Node:
    def __init__(self, v: int, kids: list["Node"]) -> None:
        self.v = v
        self.kids = kids

    def total(self):
        if self.kids:
            return self.v + sum(k.total() for k in self.kids)
        return self.v

    def depth(self):
        best = 0
        for k in self.kids:
            best = max(best, k.depth())
        return best + 1


class Link:
    def __init__(self, v: int, nxt: "Link | None") -> None:
        self.v = v
        self.nxt = nxt

    def total(self):
        if self.nxt is not None:
            return self.v + self.nxt.total()
        return self.v


t = Node(1, [Node(2, []), Node(3, [Node(4, [])])])
print(t.total(), t.depth(), Link(1, Link(2, Link(3, None))).total())
