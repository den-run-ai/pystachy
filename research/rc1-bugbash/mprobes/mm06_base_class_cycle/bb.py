import ba

class Mid(ba.Base):
    def who(self) -> str:
        return "mid+" + super().who()
