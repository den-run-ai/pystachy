class Money:
    def __init__(self, cents: int) -> None:
        self.cents = cents
    def __str__(self) -> str:
        return f"${self.cents // 100}.{self.cents % 100:02d}"
    def __repr__(self) -> str:
        return f"Money({self.cents})"

m = Money(1234)
print(m, repr(m), [m], f"{m!r} {m}")
