# error: recursion_own_calls_mutual.py:14: error: cannot infer what a() returns: it calls itself before a return statement does; annotate its return type (compiling
# mutual recursion: a() reached again through b(), whose return is not a()'s own: no guess
class Tree:
    def __init__(self, v: int, kids: list["Tree"]) -> None:
        self.v = v
        self.kids = kids


def a(n):
    return 1 + sum(b(k) for k in n.kids)


def b(n):
    return 2 * sum(a(k) for k in n.kids) + 1


print(a(Tree(1, [Tree(2, [Tree(3, [])])])))
