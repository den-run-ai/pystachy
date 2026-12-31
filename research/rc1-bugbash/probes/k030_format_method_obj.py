class P:
    def __init__(self, x: int) -> None:
        self.x = x
    def __format__(self, spec: str) -> str:
        return f"P<{self.x:{spec}}>"

print("{:03d}".format(P(5)), f"{P(7):>4}")
