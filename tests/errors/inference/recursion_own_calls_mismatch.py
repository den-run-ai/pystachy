# error: recursion_own_calls_mismatch.py:10: error: cannot infer what avg() returns: it calls itself before a return statement does; annotate its return type (compiling avg(Tree) for the call at
# 1 + ... guesses an int, and the return gives a float: today's error
class Tree:
    def __init__(self, v: int, kids: list["Tree"]) -> None:
        self.v = v
        self.kids = kids


def avg(n):
    return 1 + sum(avg(k) for k in n.kids) / 2


print(avg(Tree(1, [Tree(2, [])])))
