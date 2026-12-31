class M:
    @staticmethod
    def half(x: float) -> float:
        return x / 2
    @classmethod
    def twice(cls, x: float) -> float:
        return x * 2

print(M.half(3), M.twice(3), M.half(2.5))
