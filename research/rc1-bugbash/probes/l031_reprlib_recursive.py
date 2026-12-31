import reprlib

class Tree:
    def __init__(self) -> None:
        self.kids: list[Tree] = []
    @reprlib.recursive_repr()
    def __repr__(self) -> str:
        return f"Tree({self.kids})"

t = Tree()
t.kids.append(t)
print(repr(t))
