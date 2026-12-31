# error: recursion_own_calls_group.py:14: error: cannot infer what f() returns: it calls itself before a return statement does; annotate its return type (compiling f(Tree) for the call at
# the operand that would give the type calls h(), which calls f(): no guess
class Tree:
    def __init__(self, v: int, kids: list["Tree"]) -> None:
        self.v = v
        self.kids = kids


def h(n):
    return len(n.kids) + (f(n.kids[0]) if n.kids else 0)


def f(n):
    return sum(f(k) for k in n.kids) + h(n)


print(f(Tree(1, [Tree(2, [])])))
