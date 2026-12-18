class Base:
    def visit(self) -> str:
        return "base"


import cyb_role_b  # noqa: E402


class Role:
    def ping(self) -> str:
        return "role"


class Child(cyb_role_b.Mid, Role):
    pass
