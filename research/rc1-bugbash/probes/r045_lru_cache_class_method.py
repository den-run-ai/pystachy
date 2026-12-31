from functools import lru_cache

class P:
    @staticmethod
    @lru_cache(maxsize=4)
    def slow(n: int) -> int:
        return n * n

print(P.slow(3), P.slow(3), P.slow(4))
