class Base:
    def visit(self) -> str:
        return "base"


import cyb_k  # noqa: E402


class Sub(cyb_k.Mid):
    def visit(self) -> str:
        return "sub+" + super().visit()
