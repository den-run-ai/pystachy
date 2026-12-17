import tomllib

def fib(n: int) -> int:
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a
def mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0
def clamp(v: int, lo: int = 0, hi: int = 10) -> int:
    return max(lo, min(hi, v))
def acc(*vals: int, scale: int = 1) -> int:
    t = 0
    for v in vals:
        t += v * scale
    return t
print(fib(30), mean([1.5, 2.5, 3.0]), clamp(-5), clamp(50), clamp(5, hi=3), acc(1, 2, 3, scale=2))
print(str({"fib": fib(10), "mean": mean([2.0])}))
