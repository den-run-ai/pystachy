class P:
    unit = "cm"
    def __init__(self, v: int) -> None:
        self.v = v
    @property
    def label(self) -> str:
        return f"{self.v}{self.unit}"

p = P(3)
print(p.label)
P.unit = "mm"
print(p.label)
