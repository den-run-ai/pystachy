# error: class 'Tree.Node' cannot be used as a value: it is a class template (its __init__ has a parameter without an annotation), whose objects are its specializations'; annotate the parameters
# A nested class template read through an object, not called, is a class object as a value
class Tree:
    class Node:
        def __init__(self, v):
            self.v = v

    def get(self):
        return self.Node


print(Tree().get()(3).v)
