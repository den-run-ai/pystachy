# error: Tree.Node(...), of a nested class template, is not supported through an object here: class Other, which the object may be of, binds Node otherwise; annotate the parameters of Tree.Node.__init__, so that its class object is a value
# self.Inner(...) of a nested class template where a subclass binds Inner otherwise, which CPython
# calls for that subclass's objects
class Tree:
    class Node:
        def __init__(self, v):
            self.v = v

    def make(self, v: int) -> int:
        return self.Node(v).v


class Other(Tree):
    class Node:
        def __init__(self, v):
            self.v = v * 10


print(Tree().make(1), Other().make(1))
