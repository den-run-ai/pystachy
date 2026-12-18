class Base:
    def visit(self) -> str:
        return "base"


import cyb_d  # noqa: E402


class Sub(cyb_d.Mid):
    def visit(self) -> str:
        return "sub+" + super().visit()
