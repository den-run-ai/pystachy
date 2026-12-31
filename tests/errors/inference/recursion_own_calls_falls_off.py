# error: recursion_own_calls_falls_off.py:11: error: cannot infer what f() returns: it calls itself before a return statement does; annotate its return type (compiling f(Tree) for the call at
# it may end without a return, which returns None: no guess
class Tree:
    def __init__(self, v: int, kids: list["Tree"]) -> None:
        self.v = v
        self.kids = kids


def f(n):
    if n.kids:
        return 1 + sum(f(k) for k in n.kids)


print(f(Tree(1, [])))
