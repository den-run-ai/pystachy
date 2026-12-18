class Type:
    def __init__(self, name: str) -> None:
        self.name = name

    def accept(self, v: "Visitor[T]") -> "T":
        return v.visit(self)


class Pair(Type):
    def __init__(self, left: Type, right: Type) -> None:
        super().__init__(left.name + "*" + right.name)
        self.left = left
        self.right = right


from cyb_q import Both, T, Translator, Visitor  # noqa: E402


class Namer(Visitor[str]):
    def visit(self, t: Type) -> str:
        return "<" + t.name + ">"


class Primer(Translator):
    def visit(self, t: Type) -> Type:
        return Type(t.name + "'")


class Swapper(Both):
    def visit(self, t: Type) -> Pair:
        p = super().visit(t)
        return Pair(p.right, p.left)
