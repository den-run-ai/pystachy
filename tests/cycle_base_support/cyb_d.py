import cyb_c


class Mid(cyb_c.Base):
    def visit(self) -> str:
        return "mid+" + super().visit()
