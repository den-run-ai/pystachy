class MathU:
    @staticmethod
    def clamp(x: int, lo: int, hi: int) -> int:
        return lo if x < lo else hi if x > hi else x

print(MathU.clamp(5, 0, 3), MathU().clamp(-1, 0, 3))
