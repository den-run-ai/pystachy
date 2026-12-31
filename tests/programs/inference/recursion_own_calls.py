# A recursive function whose only return is arithmetic on its own calls, with its base case an
# empty iteration: what the operand that calls nothing gives, combined with itself (1 + 1, an
# int; [n.v] + [n.v], a list of ints), checked against what the return gives once compiled so
class Tree:
    def __init__(self, v: int, kids: list["Tree"]) -> None:
        self.v = v
        self.kids = kids


def count(n):
    return 1 + sum(count(k) for k in n.kids)


def depth(n):
    return max((depth(k) for k in n.kids), default=0) + 1


def walk(n):
    return [n.v] + [x for k in n.kids for x in walk(k)]


t = Tree(1, [Tree(2, []), Tree(3, [Tree(4, [])])])
print(count(t), depth(t), walk(t))
