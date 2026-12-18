from cyb_a import Base


class Mid(Base):
    def __init__(self, tag: str) -> None:
        super().__init__(tag)
        self.depth = 1

    def visit(self) -> str:
        return "mid" + str(self.depth) + "+" + super().visit()


class Mid2(Mid):
    def visit(self) -> str:
        return "mid2+" + super().visit()
