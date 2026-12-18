import cyb_e


class Mid(cyb_e.Base):
    def visit(self) -> str:
        return "mid+" + super().visit()
