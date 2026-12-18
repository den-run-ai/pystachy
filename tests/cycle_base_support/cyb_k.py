import cyb_j


class Mid(cyb_j.Base):
    def visit(self) -> str:
        return "mid+" + super().visit()
