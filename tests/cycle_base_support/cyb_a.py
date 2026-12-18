class Base:
    def __init__(self, tag: str) -> None:
        self.tag = tag

    def visit(self) -> str:
        return "base:" + self.tag


def run() -> str:
    return Sub("s").visit() + " " + Sub2("t").visit()


from cyb_b import Mid, Mid2  # noqa: E402


class Sub(Mid):
    def visit(self) -> str:
        return "sub+" + super().visit()


class Sub2(Mid2):
    pass
