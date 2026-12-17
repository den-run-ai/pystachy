import tomllib

from typing import Callable
def counter(start: int) -> Callable[[], int]:
    n = start
    def step() -> int:
        nonlocal n
        n += 1
        return n
    return step
c = counter(10)
print(c(), c(), c())
def adder(k: float) -> Callable[[float], float]:
    return lambda x: x + k
fs = [adder(i / 2) for i in range(4)]
print([f(1.0) for f in fs])
total = 0
def bump(v: int) -> None:
    global total
    total += v
for i in range(5):
    bump(i)
print(total, str("[1, 2.5]"))
