# error: attribute 'Node' of 'Tree' objects is not supported: their class binds Node to a nested class template (Tree.Node), which CPython reads where the object's own is unset; rename the attribute
# An instance attribute of the name its class binds to a nested class template: CPython reads the
# class where the object's own attribute is unset
class Tree:
    class Node:
        def __init__(self, v):
            self.v = v

    def make(self, v: int) -> int:
        return self.Node(v).v

    def shadow(self) -> None:
        self.Node = Tree.Node


t = Tree()
print(t.make(1))
