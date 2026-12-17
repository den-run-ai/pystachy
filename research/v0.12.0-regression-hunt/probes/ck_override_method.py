from typing import Callable, ClassVar


class Base:
    def key(self, v: int) -> int:
        return v

    def sort(self, xs: list[int]) -> list[int]:
        return sorted(xs, key=self.key)


class Rev(Base):
    def key(self, v: int) -> int:
        return -v


class AbsK(Base):
    def key(self, v: int) -> int:
        return abs(v)


xs = [3, -5, 1, -2]
print([o.sort(xs) for o in [Base(), Rev(), AbsK()]])
k = Rev().key
print(list(map(k, xs)), sorted(xs, key=AbsK().key))
