# A class declared further down types no field of an earlier class at declaration: the
# field's first compiled store types it.
class Op:
    def __init__(self) -> None:
        self.kind = Branch.BOOL


class Branch:
    BOOL = 100


print(Op().kind)
