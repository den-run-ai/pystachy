class Base:
    def __init__(self) -> None:
        self._v = 1
    @property
    def v(self) -> int:
        return self._v * 10

class Sub(Base):
    @property
    def v(self) -> int:
        return super().v + 1

print(Base().v, Sub().v)
