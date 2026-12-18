import cyb_h

first = cyb_h.go()


class Base:
    def visit(self) -> str:
        return "base"


import cyb_f  # noqa: E402


class Sub(cyb_f.Mid):
    def visit(self) -> str:
        return "sub+" + super().visit()
