class Base:
    kind = "base"
    def describe(self) -> str:
        return self.kind.upper()

class A(Base):
    kind = "a"

print(Base().describe(), A().describe())
