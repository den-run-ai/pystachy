import cyb_t

first = cyb_t.go()


class Type:
    def __init__(self, name: str) -> None:
        self.name = name


import cyb_s  # noqa: E402


class Sub(cyb_s.Translator):
    def visit(self, t: Type) -> Type:
        return Type("sub+" + super().visit(t).name)
