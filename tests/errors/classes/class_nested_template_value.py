# error: class 'Tree.Node' cannot be used as a value: it is a class template (its __init__ has a parameter without an annotation), whose objects are its specializations'; annotate the parameters
# A nested class template has no class object that is a value, as a module-level one has none
class Tree:
    class Node:
        def __init__(self, v):
            self.v = v


k = Tree.Node
print(k(1).v)
