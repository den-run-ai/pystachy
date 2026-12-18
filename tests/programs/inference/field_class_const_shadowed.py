# A local with the class's name hides it: the field is typed by the value its first compiled
# store gives it, not by the class's attribute.
class Branch:
    BOOL = 100


class Label:
    def __init__(self) -> None:
        self.BOOL = "bool"


class Op:
    def __init__(self) -> None:
        Branch = Label()
        self.kind = Branch.BOOL


print(Op().kind)
